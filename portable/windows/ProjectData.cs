// Shared by the desktop UI and the read-only stdio process. Only the UI
// includes ProjectWriter.cs. Each ID selects one file under a fixed root.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

namespace RuleTrace
{
    internal sealed class Revision
    {
        public string state { get; set; }
        public string summary { get; set; }
        public string source { get; set; }
        public string date { get; set; }
        public string note { get; set; }
        public long at { get; set; }
    }

    internal sealed class Entry
    {
        public string id { get; set; }
        public string title { get; set; }
        public List<Revision> versions = new List<Revision>();
        public long until { get; set; }

        internal Revision Current { get { return versions[versions.Count - 1]; } }
        internal bool Shared(long now)
        {
            return until > now && Current.state != "DROP" && !ProjectData.NeedsReview(Current);
        }
    }

    internal sealed class Project
    {
        // Derived on read. Never persist the result of an access check.
        internal bool AccessUnknown;
        public string id { get; set; }
        public string name { get; set; }
        public int generation { get; set; }
        public List<Entry> items = new List<Entry>();
    }

    internal sealed class ProjectError : Exception
    {
        internal readonly string Code;
        internal ProjectError(string code) { Code = code; }
    }

    internal class ProjectData
    {
        protected readonly string root;
        protected const int MaxBytes = 2000000;
        internal static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);
        private static readonly Dictionary<string, Regex[]> Checks = ReadChecks();

        internal static string UserDirectory
        {
            get
            {
                string folder = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                if (String.IsNullOrEmpty(folder)) throw new ProjectError("storage");
                return Path.Combine(folder, "RuleTrace", "Projects");
            }
        }

        internal ProjectData(string folder) { root = folder; }
        internal static long Now { get { return DateTimeOffset.UtcNow.ToUnixTimeMilliseconds(); } }

        internal static JavaScriptSerializer Json()
        {
            return new JavaScriptSerializer { MaxJsonLength = MaxBytes, RecursionLimit = 16 };
        }

        private static Dictionary<string, Regex[]> ReadChecks()
        {
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("privacy.json"))
            using (var reader = new StreamReader(stream, Utf8))
                return Json().Deserialize<Dictionary<string, string[]>>(reader.ReadToEnd())
                    .ToDictionary(pair => pair.Key, pair => pair.Value.Select(pattern =>
                        new Regex(pattern, RegexOptions.CultureInvariant | RegexOptions.IgnoreCase,
                                  TimeSpan.FromMilliseconds(100))).ToArray());
        }

        internal static bool ValidId(string id)
        {
            return id != null && Regex.IsMatch(id, @"\A[a-f0-9]{32}\z");
        }

        protected static void Require(bool ok, string code = "invalid")
        {
            if (!ok) throw new ProjectError(code);
        }

        internal static string Normal(string s)
        {
            return Regex.Replace(s.Normalize(NormalizationForm.FormKC), @"\s+", " ").Trim().ToUpperInvariant();
        }

        // A stricter decision check must not make old project history unreadable.
        internal static bool NeedsReview(Revision r)
        {
            return r.state == "RULE" && Checks["pendingDecision"].Any(re => re.IsMatch(Normal(r.summary)));
        }

        protected static void CheckText(string s, int max, bool optional = false)
        {
            Require(s != null && (optional || s.Length > 0) && s.Length <= max && s.Trim() == s &&
                s.IndexOfAny(new[] { '\r', '\n', '\u2028', '\u2029' }) < 0);
            string normalized = s.Normalize(NormalizationForm.FormKC);
            Require(!Checks["sensitive"].Any(r => r.IsMatch(normalized)), "sensitive");
        }

        protected static void Validate(Project p)
        {
            Require(p != null && ValidId(p.id) && p.generation >= 1 && p.items != null);
            CheckText(p.name, 60);
            Require(p.items.Count <= 100 && p.items.Sum(e => e.versions.Count) <= 400, "limit");
            var ids = new HashSet<string>();
            var titles = new HashSet<string>();
            foreach (var e in p.items)
            {
                CheckText(e.title, 64);
                Require(ValidId(e.id) && ids.Add(e.id) && titles.Add(Normal(e.title)) && e.versions.Count > 0);
                Require(e.until >= 0 && (e.Current.state != "DROP" || e.until == 0));
                Revision previous = null;
                foreach (var v in e.versions)
                {
                    CheckText(v.summary, 500);
                    CheckText(v.note, 120, true);
                    Require(v.at > 0 && (previous != null || (v.state != "DROP" && v.note == "")));
                    Require(new[] { "MEETING", "CHAT", "DOC", "MAIL", "MANUAL" }.Contains(v.source));
                    Require(new[] { "RULE", "OPEN", "DROP" }.Contains(v.state));
                    DateTime day;
                    Require(v.date == "-" || DateTime.TryParseExact(v.date, "yyyy-MM-dd",
                        CultureInfo.InvariantCulture, DateTimeStyles.None, out day));
                    Require(previous == null || previous.state != v.state ||
                        previous.summary != v.summary, "duplicate");
                    if (v.state == "RULE")
                    {
                        Require(previous == null || previous.state == "RULE" ||
                            Normal(previous.summary) != Normal(v.summary), "unresolved");
                        Require(!Checks["unresolved"].Any(r => r.IsMatch(Normal(v.summary))), "unresolved");
                    }
                    previous = v;
                }
            }
        }

        protected string FileName(string id)
        {
            Require(ValidId(id));
            return Path.Combine(root, id + ".rtp");
        }

        protected static byte[] Purpose(string id) { return Utf8.GetBytes("RuleTrace/projects/v1/" + id); }

        // Keeping a separate receipt for this exact encrypted file prevents
        // restoring an older .rtp alone from reactivating a prior grant.
        internal string Receipt(string id)
        {
            Require(ValidId(id));
            return Path.Combine(root, "Access", id + ".current");
        }

        internal static byte[] Stamp(byte[] bytes)
        {
            using (var hash = SHA256.Create()) return hash.ComputeHash(bytes);
        }

        private bool MatchesReceipt(string id, byte[] bytes)
        {
            try
            {
                using (var f = new FileStream(Receipt(id), FileMode.Open, FileAccess.Read,
                                             FileShare.Read | FileShare.Delete))
                using (var reader = new BinaryReader(f))
                    return f.Length == 32 && Stamp(bytes).SequenceEqual(reader.ReadBytes(32));
            }
            catch (IOException) { return false; }
            catch (UnauthorizedAccessException) { return false; }
        }

        protected static byte[] ReadBytes(string path, bool allowEmpty = false)
        {
            using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete))
            {
                Require((allowEmpty || file.Length > 0) && file.Length <= MaxBytes);
                using (var reader = new BinaryReader(file))
                    return reader.ReadBytes((int)file.Length);
            }
        }

        internal Project Read(string id)
        {
            byte[] bytes = ReadBytes(FileName(id));
            byte[] clear = ProtectedData.Unprotect(bytes, Purpose(id), DataProtectionScope.CurrentUser);
            Project result = Json().Deserialize<Project>(Utf8.GetString(clear));
            Validate(result);
            Require(result.id == id);
            if (result.items.Any(e => e.until > 0) && !MatchesReceipt(id, bytes))
            {
                result.AccessUnknown = true;
                foreach (var e in result.items) e.until = 0;
            }
            return result;
        }
    }
}
