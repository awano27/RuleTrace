// Available only to the embedded UI. No paths or full project replacements
// are accepted from JavaScript. Check the observed generation under a lock.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using Map = System.Collections.Generic.Dictionary<string, object>;

namespace RuleTrace
{
    internal sealed class ProjectWriter : ProjectData
    {
        private readonly Action<string, string, string> swap;
        internal ProjectWriter(string folder, Action<string, string, string> swap = null) : base(folder)
        {
            this.swap = swap ?? File.Replace;
        }

        private static void Fields(Map data, params string[] names)
        {
            Require(data.Count == names.Length && names.All(data.ContainsKey));
        }

        private static string Text(Map data, string key)
        {
            Require(data.ContainsKey(key) && data[key] is string);
            return (string)data[key];
        }

        private IEnumerable<string> Ids()
        {
            if (!Directory.Exists(root)) return Enumerable.Empty<string>();
            return Directory.EnumerateFiles(root, "*.rtp").Select(Path.GetFileNameWithoutExtension).Where(ValidId);
        }

        private object Index()
        {
            var rows = new List<object>();
            int skipped = 0;
            long now = Now, nextExpiry = 0;
            foreach (string id in Ids())
            {
                try
                {
                    var p = Read(id);
                    var shared = p.items.Where(e => e.Shared(now)).ToList();
                    foreach (var entry in shared)
                        if (nextExpiry == 0 || entry.until < nextExpiry) nextExpiry = entry.until;
                    rows.Add(new { p.id, p.name, count = p.items.Count, accessUnknown = p.AccessUnknown,
                        shared = p.AccessUnknown ? (int?)null : shared.Count });
                }
                catch (Exception) { ++skipped; }
            }
            string exe = Path.Combine(Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location),
                "RuleTrace-MCP.exe");
            return new { projects = rows, skipped, nextExpiry, command = File.Exists(exe) ? exe : "" };
        }

        private void Write(Project p, bool create)
        {
            Validate(p);
            string path = FileName(p.id);
            byte[] bytes = ProtectedData.Protect(Utf8.GetBytes(Json().Serialize(p)),
                Purpose(p.id), DataProtectionScope.CurrentUser);
            Require(bytes.Length <= MaxBytes, "limit");
            string receipt = Receipt(p.id);
            if (p.items.Any(e => e.until > 0) || File.Exists(receipt))
            {
                // Publish the receipt first. Interruption between the two
                // atomic replacements preserves the old data, with access off.
                Directory.CreateDirectory(Path.GetDirectoryName(receipt));
                Replace(receipt, Stamp(bytes), !File.Exists(receipt));
            }
            Replace(path, bytes, create);
        }

        // A short-lived Windows file lock can prevent ReplaceFile from
        // releasing the original name (1175). Retry only that swap, under
        // the same writer lock, while both files still hold the same bytes.
        private void SwapExisting(string temp, string path, byte[] bytes)
        {
            // An interrupted receipt can be empty. Explicit stop-all may
            // replace it, but an empty encrypted project must never be replaced.
            bool receipt = path.EndsWith(".current", StringComparison.Ordinal);
            byte[] prior = ReadBytes(path, receipt);
            string backup = temp + ".previous";
            int[] delays = { 40, 100, 250, 500 };
            for (int attempt = 0; ; attempt++)
            {
                try { swap(temp, path, backup); break; }
                catch (IOException ex)
                {
                    if (!File.Exists(path) && File.Exists(backup) && prior.SequenceEqual(ReadBytes(backup, receipt)))
                    {
                        File.Move(backup, path);
                        throw;
                    }
                    int code = ex.HResult & 0xffff;
                    if (attempt == delays.Length || (code != 1175 && code != 32 && code != 33) ||
                        File.Exists(backup)) throw;
                    Thread.Sleep(delays[attempt]);
                    Require(prior.SequenceEqual(ReadBytes(path, receipt)) && bytes.SequenceEqual(ReadBytes(temp)), "changed");
                }
            }
            DiscardTemporary(backup);
        }

        private static void DiscardTemporary(string path)
        {
            // A leftover encrypted temporary file must not turn a successful
            // commit into a reported failure or mask the original error.
            try { File.Delete(path); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }

        private void Replace(string path, byte[] bytes, bool create)
        {
            string temp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
            bool created = false;
            try
            {
                using (var file = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    created = true;
                    file.Write(bytes, 0, bytes.Length);
                    file.Flush(true);
                }
                if (create) File.Move(temp, path);
                else SwapExisting(temp, path, bytes);
            }
            finally { if (created) DiscardTemporary(temp); }
        }

        private Project Create(string name)
        {
            CheckText(name, 60);
            foreach (var id in Ids())
            {
                Project existing;
                try { existing = Read(id); }
                // The encrypted name cannot be checked while a project is busy.
                // Only new projects are blocked. Existing IDs remain usable.
                catch (Exception) { throw new ProjectError("catalog"); }
                Require(Normal(existing.name) != Normal(name), "exists");
            }
            return new Project { id = Guid.NewGuid().ToString("N"), name = name };
        }

        private static void Append(Project project, Map data)
        {
            Fields(data, "op", "id", "generation", "name", "entry", "title", "summary", "source", "date", "state", "note");
            string entry = Text(data, "entry"), title = Text(data, "title");
            var item = project.items.Find(e => e.id == entry);
            if (entry == "")
            {
                Require(!project.items.Any(e => Normal(e.title) == Normal(title)), "exists");
                item = new Entry { id = Guid.NewGuid().ToString("N"), title = title };
                project.items.Add(item);
            }
            Require(item != null && item.title == title);
            item.versions.Add(new Revision {
                source = Text(data, "source"), date = Text(data, "date"), state = Text(data, "state"),
                summary = Text(data, "summary"), note = Text(data, "note"), at = Now
            });
            Require(!NeedsReview(item.Current), "unresolved");
            item.until = 0;
        }

        private static void ChangeAccess(Project project, Map data)
        {
            Fields(data, "op", "id", "generation", "entry", "version", "hours");
            string entry = Text(data, "entry");
            Require(data["version"] is int && data["hours"] is int);
            int hours = (int)data["hours"], version = (int)data["version"];
            if (entry == "" && hours == 0 && version == 0)
            {
                foreach (var item in project.items) item.until = 0;
                return;
            }
            var target = project.items.Find(e => e.id == entry);
            Require(target != null && target.versions.Count == version, "changed");
            Require(hours == 0 || ((hours == 1 || hours == 8) && target.Current.state != "DROP"));
            Require(hours == 0 || !NeedsReview(target.Current), "unresolved");
            target.until = hours == 0 ? 0 : Now + hours * 3600000L;
        }

        internal object Apply(Map data)
        {
            string op = Text(data, "op");
            if (op == "index") { Fields(data, "op"); return Index(); }
            string id = Text(data, "id");
            if (op == "read") { Fields(data, "op", "id"); return Read(id); }
            Require(op == "append" || op == "create" || op == "access");
            bool create = id == "";
            Require((create && op != "access") || (!create && op != "create" && ValidId(id)));
            Require(data.ContainsKey("generation") && data["generation"] is int);
            Directory.CreateDirectory(root);
            using (new FileStream(Path.Combine(root, "writer.lock"), FileMode.OpenOrCreate, FileAccess.Write, FileShare.None))
            {
                Project p = create ? Create(Text(data, "name")) : Read(id);
                Require(p.generation == (int)data["generation"], "changed");
                if (p.AccessUnknown)
                {
                    // Do not let a routine edit silently resolve an unknown
                    // permission state or resurrect unrelated grants.
                    Require(op == "access" && Text(data, "entry") == "" &&
                        Object.Equals(data["version"], 0) && Object.Equals(data["hours"], 0), "access");
                }
                if (op == "create") Fields(data, "op", "id", "generation", "name");
                if (op == "append") Append(p, data);
                if (op == "access") ChangeAccess(p, data);
                ++p.generation;
                Write(p, create);
                Project saved = Read(p.id);
                Require(saved.generation == p.generation && !saved.AccessUnknown, "storage");
                return saved;
            }
        }

        internal string Reply(string token, string input)
        {
            try
            {
                var data = Json().DeserializeObject(input) as Map;
                Require(data != null);
                var value = Apply(data);
                var project = value as Project;
                if (project != null && project.AccessUnknown)
                    value = new { project.id, project.name, project.generation, project.items, accessUnknown = true };
                return Json().Serialize(new { channel = "projects", token, value });
            }
            catch (Exception ex)
            {
                var problem = ex as ProjectError;
                return Json().Serialize(new {
                    channel = "projects", token, error = problem == null ? "storage" : problem.Code
                });
            }
        }
    }
}
