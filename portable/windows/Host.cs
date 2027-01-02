// The only page allowed to drive the reader is the embedded RuleTrace build.
// There is deliberately no command to select another app, execute code or
// provide free-form search terms. The reader takes a short request ID only.
// Local project operations have a separate, bounded request envelope.
using System;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace RuleTrace
{
    internal sealed class Host : Form
    {
        internal const string Page = "https://ruletrace.invalid/";
        private static readonly Regex Command = new Regex(@"\A(receive|cancel):([A-F0-9]{12})\z");
        private readonly Func<string, CancellationToken, Task<string>> receive;
        private readonly ProjectWriter projects;
        private readonly WebView2 browser;
        private CancellationTokenSource pending;
        private bool stopping, unconfirmed, unsavedReport;
        private string request;
        internal CoreWebView2 Web { get { return browser.CoreWebView2; } }

        internal Host(Func<string, CancellationToken, Task<string>> receive, string profile, string projectRoot = null,
            Func<bool> confirmExit = null)
        {
            this.receive = receive;
            projects = new ProjectWriter(projectRoot ?? ProjectData.UserDirectory);
            Text = "RuleTrace — M365 Copilot";
            StartPosition = FormStartPosition.CenterScreen;
            MinimumSize = new Size(500, 440);
            ClientSize = new Size(1250, 830);
            browser = new WebView2 {
                Dock = DockStyle.Fill,
                CreationProperties = new CoreWebView2CreationProperties {
                    UserDataFolder = profile, IsInPrivateModeEnabled = true
                }
            };
            Controls.Add(browser);
            FormClosing += (sender, e) => {
                // A second, queued stop may still be waiting for the generation
                // returned by the first write. Keep the WebView alive until then.
                if (e.CloseReason == CloseReason.UserClosing && (stopping ||
                    ((unconfirmed || unsavedReport) && !(confirmExit ?? ConfirmExit)())))
                {
                    e.Cancel = true;
                    return;
                }
                Cancel();
            };
        }

        private bool ConfirmExit()
        {
            string warning = "";
            if (unconfirmed) warning += "共有停止を確認できない案件があります。終了しても共有が続く可能性があります。\n" +
                "Some sharing stops are unconfirmed. Access may continue after closing.\n\n";
            if (unsavedReport) warning += "連携チェックに未保存の変更があります。終了すると変更は失われます。\n" +
                "Unsaved handoff check changes will be lost if you close the app.\n\n";
            return MessageBox.Show(this,
                warning + "終了しますか？ / Exit anyway?",
                "RuleTrace", MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2)
                == DialogResult.Yes;
        }

        internal async Task Initialize()
        {
            byte[] page;
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("RuleTrace.html"))
            using (var reader = new StreamReader(stream, Encoding.UTF8))
            {
                page = Encoding.UTF8.GetBytes(reader.ReadToEnd().Replace("<head>",
                    "<head><meta name=\"ruletrace-host\" content=\"windows\">"));
            }
            await browser.EnsureCoreWebView2Async();
            Web.Settings.AreHostObjectsAllowed = false;
            Web.Settings.AreDevToolsEnabled = false;
            Web.Settings.IsGeneralAutofillEnabled = false;
            Web.Settings.IsPasswordAutosaveEnabled = false;
            Web.Settings.IsStatusBarEnabled = false;
            Web.Settings.AreDefaultContextMenusEnabled = false;
            Web.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All);
            Web.WebResourceRequested += (sender, e) => {
                bool allowed = e.Request.Uri == Page && e.Request.Method == "GET" &&
                    e.ResourceContext == CoreWebView2WebResourceContext.Document;
                e.Response = Web.Environment.CreateWebResourceResponse(
                    new MemoryStream(allowed ? page : new byte[0], false), allowed ? 200 : 403,
                    allowed ? "OK" : "Forbidden", "Content-Type: text/html; charset=utf-8\r\nCache-Control: no-store");
            };
            Web.NavigationStarting += (sender, e) => {
                // Reloading the whole page would discard the list of failed
                // stops. The project's Refresh button still reads from disk.
                if (e.Uri != Page || stopping || unconfirmed) e.Cancel = true;
                else Cancel();
            };
            Web.NewWindowRequested += (sender, e) => e.Handled = true;
            Web.ProcessFailed += delegate { Stopping(false); Cancel(); };
            Web.WebMessageReceived += OnCommand;
            Web.Navigate(Page);
        }

        private void Stopping(bool busy)
        {
            stopping = busy;
            Text = busy ? "RuleTrace — 共有を停止中 / Stopping sharing…" :
                unconfirmed ? "RuleTrace — 共有停止を確認 / Check sharing" : "RuleTrace — M365 Copilot";
        }

        private void Cancel()
        {
            var previous = pending;
            pending = null;
            request = null;
            if (previous != null) previous.Cancel();
        }

        private async void OnCommand(object sender, CoreWebView2WebMessageReceivedEventArgs e)
        {
            if (e.Source != Page || Web.Source != Page) return;
            string message;
            try { message = e.TryGetWebMessageAsString(); }
            catch (ArgumentException) { return; }
            if (message == null || message.Length > 8192) return;
            if (message == "report-dirty" || message == "report-clean")
            {
                unsavedReport = message == "report-dirty";
                return;
            }
            if (message == "stop-unconfirmed" || message == "stop-cleared")
            {
                unconfirmed = message == "stop-unconfirmed";
                Stopping(stopping);
                return;
            }
            if (message == "stopping" || message == "settled")
            {
                Stopping(message == "stopping");
                return;
            }
            if (message.StartsWith("project:", StringComparison.Ordinal))
            {
                if (message.Length < 23 || message[20] != ':') return;
                string token = message.Substring(8, 12);
                if (!Regex.IsMatch(token, @"\A[A-F0-9]{12}\z")) return;
                try
                {
                    string result = await Task.Run(() => projects.Reply(token, message.Substring(21)));
                    if (!IsDisposed && Web.Source == Page) Web.PostWebMessageAsJson(result);
                }
                catch (InvalidOperationException) { }
                catch (System.Runtime.InteropServices.COMException) { }
                return;
            }
            if (message.Length > 20) return;
            Match match = Command.Match(message);
            if (!match.Success) return;
            string id = match.Groups[2].Value;
            if (match.Groups[1].Value == "cancel")
            {
                if (id == request) Cancel();
                return;
            }
            Cancel();
            var job = new CancellationTokenSource(TimeSpan.FromMinutes(5));
            pending = job;
            request = id;
            string text = null;
            try
            {
                try { text = await Task.Run(() => receive(id, job.Token), job.Token); }
                catch (OperationCanceledException) { return; }
                catch (Exception) { } // Never include OS/provider exceptions in a reply.
                if (job != pending || job.IsCancellationRequested || IsDisposed || Web.Source != Page) return;
                if (text == null || text.Length > RuleTrace.Capture.Limit) text = null;
                Web.PostWebMessageAsJson(new JavaScriptSerializer().Serialize(new { id, text, error = text == null }));
            }
            catch (InvalidOperationException) { } // Window was closed.
            catch (System.Runtime.InteropServices.COMException) { }
            finally
            {
                if (pending == job) { pending = null; request = null; }
                job.Dispose();
            }
        }
    }

    internal static class Program
    {
        [STAThread]
        private static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            string profile = Path.Combine(Environment.GetFolderPath(
                Environment.SpecialFolder.LocalApplicationData), "RuleTrace", "WebView2");
            using (var host = new Host(new Capture().WaitForReply, profile))
            {
                host.Shown += async delegate {
                    try { await host.Initialize(); }
                    catch (Exception)
                    {
                        if (host.IsDisposed) return;
                        MessageBox.Show(host,
                            "起動できません。WebView2 の利用可否を確認するか、RuleTrace.html をお使いください。\n" +
                            "Cannot start. Check WebView2 availability or open RuleTrace.html.",
                            "RuleTrace", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                        host.Close();
                    }
                };
                Application.Run(host);
            }
        }
    }
}
