// Windows-only integration checks. Use an owned RichTextBox and a WebView
// with an injected answer provider. Never touch the user's apps or clipboard.
using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Automation;
using System.Windows.Forms;

namespace RuleTrace
{
    internal static class WindowsChecks
    {
        private const string Id = "49F362FD2B60";
        private static string Reply(string id)
        {
            return "RTBEGIN-" + id + "\nMEETING | RULE | - | 予約の48時間前まで無料、以降25%。\n" +
                "CHAT | OPEN | - | 記載文面は未決\nMAIL | DROP | - | 24時間前を撤回\n" +
                "DOC | NA | - | 読み取り不可\nRTEND-" + id;
        }

        private static void Check(bool ok, string context)
        {
            if (!ok) throw new InvalidOperationException(context);
        }

        private static void GuardChecks()
        {
            var handle = new IntPtr(101);
            string family = null, result = Reply(Id);
            int searches = 0;
            var token = CancellationToken.None;
            var reader = new Capture(() => handle, h => family,
                (h, id, t) => { searches++; return result; });
            foreach (string value in new[] { null, "unknown", "Microsoft.Copilot_8wekyb3d8bbwe",
                                            Capture.Family + ".other" })
            {
                family = value;
                Check(reader.TryOnce(Id, token) == null && searches == 0, "unexpected package read");
            }
            family = Capture.Family;
            Check(reader.TryOnce(Id, token) == result && searches == 1, "matching package and frame");
            foreach (string value in new[] { "RTBEGIN-" + Id + " and RTEND-" + Id,
                Reply("DEADBEEFCAFE"), Reply(Id).Substring(0, 50),
                Reply(Id).Replace("48", new string('0', Capture.Limit)), null })
            {
                result = value;
                Check(reader.TryOnce(Id, token) == null, "bad frame");
            }
            reader = new Capture(() => handle, h => family, (h, id, t) => {
                handle = new IntPtr(102); return Reply(Id);
            });
            Check(reader.TryOnce(Id, token) == null, "focus changed in flight");
            using (var cancel = new CancellationTokenSource())
            {
                cancel.Cancel();
                try { reader.TryOnce(Id, cancel.Token); throw new Exception("cancel ignored"); }
                catch (OperationCanceledException) { }
            }
            Console.WriteLine("Foreground identity, focus switch, request, bounds and cancellation passed.");
        }

        private static async Task RangeChecks(Host host)
        {
            using (var box = new RichTextBox())
            {
                box.Text = "before\nRTBEGIN-" + Id + " ... RTEND-" + Id + "\n" + Reply(Id) + "\nafter";
                host.Controls.Add(box);
                IntPtr handle = box.Handle;
                string found = await Task.Run(() => {
                    var element = AutomationElement.FromHandle(handle);
                    var pattern = (TextPattern)element.GetCurrentPattern(TextPattern.Pattern);
                    Check(Capture.FindReply(pattern.DocumentRange, Id, CancellationToken.None, () => false)
                        == null, "switched focus before reading");
                    return Capture.FindReply(pattern.DocumentRange, Id, CancellationToken.None, () => true);
                });
                Check(found != null && found.Replace("\r\n", "\n").Replace('\r','\n') == Reply(Id),
                    "owned Windows text provider did not expose the marked reply");
                box.Text = "RTBEGIN-" + Id + "\nRTEND-" + Id + "\npartial\nRTEND-" + Id;
                bool reachedRead = false;
                await Task.Run(() => {
                    var element = AutomationElement.FromHandle(handle);
                    var pattern = (TextPattern)element.GetCurrentPattern(TextPattern.Pattern);
                    Check(Capture.FindReply(pattern.DocumentRange, Id, CancellationToken.None,
                        () => { reachedRead = true; return true; }) == null, "intervening marker");
                });
                Check(!reachedRead, "read attempted on truncated reply");
            }
            Console.WriteLine("Real UI Automation range from synthetic RichTextBox passed.");
        }

        private static async Task Until(Host host, string condition, string name)
        {
            for (int attempts = 0; attempts < 160; attempts++)
            {
                if (await host.Web.ExecuteScriptAsync("!!(" + condition + ")") == "true") return;
                await Task.Delay(75);
            }
            throw new InvalidOperationException("timeout: " + name);
        }

        private static async Task BrowserChecks(Host host)
        {
            await host.Initialize();
            await Until(host, "document.querySelector('#inboxMode')?.value === 'window'", "embedded app startup");
            Check(host.Web.Source == Host.Page, "embedded origin");
            Check(await host.Web.ExecuteScriptAsync(@"(()=>{
                window.copies=[]; window.reads=0;
                Object.defineProperty(navigator,'clipboard',{value:{
                    writeText:async t=>window.copies.push(t), readText:async()=>window.reads++
                }});
                window.press=a=>document.querySelector('[data-act=""'+a+'""]').click();
                return navigator.clipboard.writeText.toString().includes('window.copies')
            })()") == "true", "synthetic clipboard unavailable");
            await host.Web.ExecuteScriptAsync("press('inbox:demo')");
            await Until(host, "document.querySelector('#inboxResult') && !copies.length && !reads", "demo");
            await host.Web.ExecuteScriptAsync(@"press('inbox:clear');
                chrome.webview.postMessage('receive:1234');
                chrome.webview.postMessage('other:AA1122334455');
                chrome.webview.postMessage('receive:49F362FD2B60\n');
                press('inbox:practice')");
            await Until(host, "document.querySelector('#inboxResult') && copies.length===1 && !reads", "one request");
            Check(calls == 1, "malformed host commands");
            await host.Web.ExecuteScriptAsync("press('inbox:rule:0'); press('apply')");
            await Until(host, "document.querySelector('.meeting')?.textContent.includes('48時間') && res.diff", "SQL worker");
            await host.Web.ExecuteScriptAsync("press('nav:inbox'); press('inbox:practice')");
            for (int i=0; i<100 && calls<2; i++) await Task.Delay(50);
            Check(calls == 2, "second request");
            await host.Web.ExecuteScriptAsync("press('inbox:cancel')");
            for (int i=0; i<100 && cancelled==0; i++) await Task.Delay(50);
            Check(cancelled == 1, "cancel did not reach provider");
            await Until(host, "document.querySelector('#main').innerText.includes('受信を中止しました') && !reads",
                "late reply ignored");
            await host.Web.ExecuteScriptAsync("press('inbox:retry'); press('inbox:practice')");
            await Until(host, "document.querySelector('.await .error') && !reads && !document.body.innerText.includes('provider-details')", "provider failure");
            Check(calls == 3, "failed request");
            // Simulate a Copilot answer in our own Chromium control. Only the
            // identity check is stubbed. Use real provider discovery and range lookup.
            IntPtr handle = host.Handle;
            preview = new Capture(() => handle, h => Capture.Family);
            await host.Web.ExecuteScriptAsync("press('inbox:clear');press('inbox:practice')");
            await Until(host, "document.querySelector('#inboxKey')", "awaiting synthetic app");
            await host.Web.ExecuteScriptAsync(@"window.addReply=split=>{
                const key=document.querySelector('#inboxKey').textContent;
                const replyBlock=document.createElement('pre');
                const text='before\nRTBEGIN-'+key+' and RTEND-'+key+'\n'+receipt.sample(key)+'\nafter';
                if(!split)replyBlock.textContent=text;
                else for(const line of text.split('\n')){
                    const child=document.createElement('span');
                    child.textContent=line+'\n';replyBlock.append(child)
                }
                document.querySelector('#main').prepend(replyBlock)
            };addReply(false)");
            await Until(host, "document.querySelector('#inboxResult') && !reads", "owned WebView2 document selection");
            await host.Web.ExecuteScriptAsync("press('inbox:clear');press('inbox:practice')");
            await Until(host, "document.querySelector('#inboxKey')", "awaiting second reply");
            await host.Web.ExecuteScriptAsync("addReply(true)");
            await Until(host, "document.querySelector('#inboxResult') && !reads", "multiple text nodes");
            Check(calls == 5, "one read for each complete answer");
            Console.WriteLine("Real UI Automation to WebView2 bridge passed, single and split text blocks.");
            await host.Web.ExecuteScriptAsync("location.href='about:blank'");
            await Task.Delay(175);
            Check(host.Web.Source == Host.Page, "navigation");
            Console.WriteLine("Embedded WebView2: rehearsal, bridge, SQLite, cancel, failure and navigation passed.");
        }

        private static int calls, cancelled;
        private static Capture preview;
        private static async Task<string> Simulate(string id, CancellationToken token)
        {
            int number = Interlocked.Increment(ref calls);
            if (number == 2)
            {
                while (!token.IsCancellationRequested) await Task.Delay(30);
                Interlocked.Increment(ref cancelled);
            }
            if (number == 3) throw new InvalidOperationException("provider-details");
            if (number > 3)
            {
                string reply = await preview.WaitForReply(id, token);
                Check(reply.Contains("48時間") && !reply.Contains("before") && !reply.Contains("after"),
                    "only the marked text");
                return reply;
            }
            return Reply(id);
        }

        [STAThread]
        private static int Main()
        {
            Application.EnableVisualStyles();
            int result = 1;
            string profile = Path.Combine(Environment.CurrentDirectory, "test-profile");
            using (var host = new Host(Simulate, profile))
            {
                host.ShowInTaskbar = false;
                host.Opacity = 0;
                host.Shown += async delegate {
                    try
                    {
                        GuardChecks();
                        await RangeChecks(host);
                        await BrowserChecks(host);
                        result = 0;
                    }
                    catch (Exception ex) { Console.Error.WriteLine(ex.ToString()); }
                    finally { host.Close(); }
                };
                Application.Run(host);
            }
            return result;
        }
    }
}
