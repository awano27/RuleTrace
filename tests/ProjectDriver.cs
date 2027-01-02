// Test-only executable. Neither this entry point nor its synthetic storage
// directory is compiled into or packaged with the app or the MCP server.
using System;
using System.IO;
using System.Security.Cryptography;

namespace RuleTrace
{
    internal static class ProjectDriver
    {
        private static int Main(string[] args)
        {
            var root = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "test-projects");
            var store = new ProjectWriter(root);
            if (args.Length == 2 && args[0] == "--project" && ProjectData.ValidId(args[1]))
            {
                using (var input = new BufferedStream(Console.OpenStandardInput()))
                using (var output = new StreamWriter(Console.OpenStandardOutput(), ProjectData.Utf8))
                    new Mcp(store, args[1]).Run(input, output);
                return 0;
            }
            if (args.Length == 2 && (args[0] == "--expire" || args[0] == "--legacy-pending" ||
                args[0] == "--legacy-unconfirmed") &&
                ProjectData.ValidId(args[1]))
            {
                var p = store.Read(args[1]);
                if (args[0] == "--expire")
                    foreach (var e in p.items) e.until = e.until == 0 ? 0 : ProjectData.Now - 1;
                else if (args[0] == "--legacy-unconfirmed")
                    p.items[0].Current.summary = "料率25%は確定していません";
                else
                    p.items[0].Current.summary = "審査はpendingです";
                byte[] bytes = ProtectedData.Protect(ProjectData.Utf8.GetBytes(ProjectData.Json().Serialize(p)),
                    ProjectData.Utf8.GetBytes("RuleTrace/projects/v1/" + p.id), DataProtectionScope.CurrentUser);
                File.WriteAllBytes(Path.Combine(root, p.id + ".rtp"), bytes);
                File.WriteAllBytes(store.Receipt(p.id), ProjectData.Stamp(bytes));
                return 0;
            }
            if (args.Length != 0) return 2;
            using (var input = new StreamReader(Console.OpenStandardInput(), ProjectData.Utf8))
            using (var output = new StreamWriter(Console.OpenStandardOutput(), ProjectData.Utf8))
                output.WriteLine(store.Reply("test", input.ReadToEnd()));
            return 0;
        }
    }
}
