// Windows-only integration checks. Use an owned RichTextBox and a WebView
// with an injected answer provider. Never touch the user's apps or clipboard.
using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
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
            var entry = new Entry { until = 1000 };
            entry.versions.Add(new Revision { state = "RULE", summary = "Fee 25%" });
            Check(entry.Shared(999) && !entry.Shared(1000) && !entry.Shared(1001), "grant expires at the exact boundary");
            Console.WriteLine("Foreground identity, focus switch, request, bounds, cancellation and grant expiry boundary passed.");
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

        // Reproduce a transient ReplaceFile failure without depending on
        // timing or another program touching an actual project.
        private static void ReplacementChecks()
        {
            string root = Path.Combine(Environment.CurrentDirectory, "test-retry");
            int swaps = 0;
            var busy = new IOException("synthetic 1175", unchecked((int)0x80070497));
            var writer = new ProjectWriter(root, (temp, path, backup) => {
                if (++swaps == 1) throw busy;
                File.Replace(temp, path, backup);
            });
            var original = (Project)writer.Apply(new Dictionary<string,object> {
                { "op", "create" }, { "id", "" }, { "name", "Retry" }, { "generation", 0 }
            });
            var cmd = new Dictionary<string,object> {
                { "op", "append" }, { "id", original.id }, { "generation", 1 }, { "name", "" },
                { "title", "Fee" }, { "entry", "" }, { "state", "RULE" }, { "summary", "25%" },
                { "note", "" }, { "source", "DOC" }, { "date", "-" }
            };
            string file = Path.Combine(root, original.id + ".rtp");
            byte[] initial = File.ReadAllBytes(file);
            writer.Apply(cmd);
            var saved = writer.Read(original.id);
            Check(swaps == 2 && saved.generation == 2 && saved.items.Count == 1 &&
                saved.items[0].versions.Count == 1, "retry repeated an edit");
            cmd["generation"] = 2;
            cmd["title"] = "Other";
            var moved = new ProjectWriter(root, (temp, path, backup) => {
                File.Move(path, backup);
                throw new IOException("synthetic 1177", unchecked((int)0x80070499));
            });
            try { moved.Apply(cmd); throw new Exception("incomplete replacement accepted"); }
            catch (IOException) { }
            Check(writer.Read(original.id).generation == 2, "original not restored");
            var changed = new ProjectWriter(root, (temp, path, backup) => {
                ++swaps;
                File.WriteAllBytes(path, initial);
                throw busy;
            });
            try { changed.Apply(cmd); throw new Exception("concurrent revision overwritten"); }
            catch (ProjectError ex) { Check(ex.Code == "changed", "expected conflict"); }
            Check(swaps == 3 && File.ReadAllBytes(file).SequenceEqual(initial), "changed file was retried");
            Console.WriteLine("ReplaceFile retry, changed-file refusal and interrupted replacement recovery passed.");
        }

        private static async Task Until(Host host, string condition, string name)
        {
            for (int attempts = 0; attempts < 160; attempts++)
            {
                if (await host.Web.ExecuteScriptAsync("!!(" + condition + ")") == "true") return;
                await Task.Delay(75);
            }
            string state = await host.Web.ExecuteScriptAsync(
                @"[!!document.querySelector('#inboxKey'),!!document.querySelector('#inboxResult'),
                   !!document.querySelector('#prOK'),!!document.querySelector('.await .error'),
                   !!document.querySelector('#dialogError')?.textContent]");
            throw new InvalidOperationException("timeout: " + name + " [key,result,review,receipt error,dialog error] " + state);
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
            // A delayed copy cannot start the native reader after opt-out.
            await host.Web.ExecuteScriptAsync(@"{
                const clipboard=navigator.clipboard, write=clipboard.writeText;
                clipboard.writeText=()=>new Promise(resolve=>window.finishWrite=()=>{clipboard.writeText=write;resolve()});
                press('inbox:practice');
                const method=document.getElementById('inboxMode');
                method.value='manual';method.dispatchEvent(new Event('change'));
                finishWrite();
            }");
            await Until(host, "document.querySelector('.await')?.innerText.includes('依頼文をコピーしました')", "opt out while copying");
            Check(calls == 0 && await host.Web.ExecuteScriptAsync("!reads && !copies.length") == "true",
                "opt-out started a native or clipboard read");
            await host.Web.ExecuteScriptAsync("press('inbox:clear');press('inbox:demo')");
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
            await ProjectChecks(host);
            await host.Web.ExecuteScriptAsync("location.href='about:blank'");
            await Task.Delay(175);
            Check(host.Web.Source == Host.Page, "navigation");
            Console.WriteLine("Embedded WebView2: rehearsal, bridge, SQLite, cancel, failure and navigation passed.");
        }

        private static async Task ProjectChecks(Host host)
        {
            await host.Web.ExecuteScriptAsync(@"window.input=(sel,value)=>{
                const el=document.querySelector(sel);
                el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}));
            };window.confirmReview=()=>{document.querySelector('#prOK').click();document.querySelector('#prCommit').click()};
            press('inbox:keep:0')");
            await Until(host, "document.querySelector('#prName')", "choose new project");
            await host.Web.ExecuteScriptAsync(@"input('#prName','FictionalPrivateName');
                input('#prTitle','キャンセル料');input('#prText','予約の48時間前まで無料、以降20%。');confirmReview()");
            await Until(host, "document.querySelector('.prSaved')", "project persisted");
            await host.Web.ExecuteScriptAsync("press('nav:projects')");
            await Until(host, "document.querySelector('.prCard')?.innerText.includes('非共有')", "private by default");
            await host.Web.ExecuteScriptAsync(@"window.projectButton=cmd=>document.querySelector('[data-act^=""projects:'+cmd+':""]').click();
                press('projects:setup')");
            await Until(host, @"document.querySelector('#prConfig')?.value.includes('RuleTrace-MCP.exe')", "server config");
            Check(await host.Web.ExecuteScriptAsync(@"(()=>{
                const config=JSON.parse(document.querySelector('#prConfig').value);
                const server=Object.values(config.mcpServers)[0];
                return server.args[0]==='--project'&&/^[a-f0-9]{32}$/.test(server.args[1])&&
                  server.tools.length===4&&!JSON.stringify(config).includes('FictionalPrivateName')
            })()") == "true", "configuration scope");
            await host.Web.ExecuteScriptAsync(@"press('close');press('projects:preview')");
            await Until(host, @"document.querySelector('#prReadPrompt')?.value.includes('get_decisions') &&
                !document.querySelector('.prExpected') && document.querySelector('.prForm').innerText.includes('決定 0件')",
                "permission preview before sharing");
            // Delay the native call, then attempt both dismiss paths while
            // approval is pending. Capture the long UI expiry timer for replay.
            Check(await host.Web.ExecuteScriptAsync(@"(()=>{
                press('close');
                const commit=projectData.commit, original=setTimeout;
                projectData.commit=(...args)=>new Promise(resolve=>window.releaseGrant=()=>{
                    projectData.commit=commit;resolve(commit(...args))
                });
                window.setTimeout=(fn,ms,...args)=>{
                    if(ms>3000000){window.expireAccess=fn;return -1}
                    return original(fn,ms,...args)
                };
                projectButton('share');confirmReview();
                D.dispatchEvent(new Event('cancel',{cancelable:true}));
                D.querySelector('[data-act=close]')?.click();
                return D.open && D.querySelector('[data-act=close]').disabled && !!window.releaseGrant
            })()") == "true", "dismissed during approval");
            await host.Web.ExecuteScriptAsync("releaseGrant()");
            await Until(host, "document.querySelector('#prShared')?.textContent.includes('1件')", "explicit access");
            Check(await host.Web.ExecuteScriptAsync(@"(()=>{
                projectButton('history');
                const clock=Date.now;Date.now=()=>clock()+3700000;
                expireAccess();press('close');
                const expired=document.querySelector('#prShared').textContent.includes('0件')&&
                    document.querySelector('.prCard').innerText.includes('共有期限切れ');
                Date.now=clock;press('projects:reload');return expired
            })()") == "true", "expiry while history is open");
            await Until(host, "document.querySelector('#prShared')?.textContent.includes('1件')", "return to real clock");
            await host.Web.ExecuteScriptAsync(@"projectButton('edit');input('#prText','予約の48時間前まで無料、以降25%。');
                input('#prNote','料率を更新');confirmReview()");
            await Until(host, @"document.querySelector('#prShared')?.textContent.includes('0件') &&
                document.querySelector('.prCard')?.innerText.includes('25%')", "superseded grant removed");
            await host.Web.ExecuteScriptAsync("projectButton('share');confirmReview()");
            await Until(host, "document.querySelector('#prShared')?.textContent.includes('1件')", "allow revised item");
            await host.Web.ExecuteScriptAsync("press('projects:preview')");
            await Until(host, @"document.querySelector('.prExpected')?.innerText.includes('25%') &&
                !document.querySelector('.prExpected').innerText.includes('20%') &&
                document.querySelector('.prExpected').innerText.includes('v2') &&
                document.querySelector('.prForm').innerText.includes('うち改訂 1件')", "current shared version");
            await host.Web.ExecuteScriptAsync("confirmReview()");
            await Until(host, @"copies.length===6 && copies[5].includes('nextOffset') && copies[5].includes('pageToken') &&
                ['get_decisions','get_open_questions','get_changes','search_context','直前・ちょうど・直後','修正案'].every(x=>copies[5].includes(x)) &&
                !/FictionalPrivateName|キャンセル料|25%|料率を更新|\.exe|--project|[a-f0-9]{12}/.test(copies[5])",
                "copy only the query, never the project or settings");
            await host.Web.ExecuteScriptAsync("press('close')");
            // An interrupted access update must be distinct from zero results.
            string receipts = Path.Combine(Environment.CurrentDirectory, "test-projects", "Access");
            string receipt = Directory.GetFiles(receipts, "*.current").Single();
            File.WriteAllBytes(receipt, new byte[0]);
            await host.Web.ExecuteScriptAsync("press('projects:reload')");
            await Until(host, @"document.querySelector('#prShared')?.innerText.includes('未確認') &&
                document.querySelector('.prWarn') && !document.querySelector('[name=prInclude]') &&
                !document.querySelector('[data-act^=""projects:share:""]') &&
                document.querySelector('.prCard')?.innerText.includes('25%')", "unknown sharing on empty receipt");
            await host.Web.ExecuteScriptAsync("press('projects:stopall')");
            await Until(host, "document.querySelector('#prShared')?.textContent.includes('0件')", "all access stopped");
            Check(File.ReadAllBytes(receipt).Length == 32, "failed to replace empty access receipt");
            Check(await host.Web.ExecuteScriptAsync(@"(()=>{
                projectButton('edit');input('#prText','通知の文面は承認待ち');
                const blocked=document.querySelector('#prOK').disabled;
                press('close');return blocked
            })()") == "true", "unresolved decision in native editor");
            Console.WriteLine("Unverified access banner, no enabled share, explicit stop-all and recovery passed.");
            await host.Web.ExecuteScriptAsync("projectButton('share');input('#prHours','8');confirmReview()");
            await Until(host, "document.querySelector('#prShared')?.textContent.includes('1件')", "fixture for MCP checks");
            Check(await host.Web.ExecuteScriptAsync("!reads && copies.length===6") == "true", "no implicit clipboard writes");
            Console.WriteLine("Synthetic M365 selection, encrypted store, revision, approval and revoke passed.");
        }

        private static async Task ReportChecks(Host host)
        {
            // Write through WebView2, without opening a system download dialog.
            string path = Path.Combine(Environment.CurrentDirectory, "test-handoff.json");
            Microsoft.Web.WebView2.Core.CoreWebView2DownloadOperation download = null;
            host.Web.DownloadStarting += (sender, e) => {
                e.ResultFilePath = path;
                e.Handled = true;
                download = e.DownloadOperation;
            };
            await host.Web.ExecuteScriptAsync(@"actOn('nav:kit');actOn('kit:handoff');
                for(const id of ['V1','V2','V3']){
                    const select=document.getElementById('ac-'+id);
                    select.value='PASS';select.dispatchEvent(new Event('change',{bubbles:true}));
                }
                actOn('kit:exportchecks')");
            for (int i = 0; i < 120 && (download == null || download.State ==
                 Microsoft.Web.WebView2.Core.CoreWebView2DownloadState.InProgress); i++) await Task.Delay(75);
            Check(download != null && download.State == Microsoft.Web.WebView2.Core.CoreWebView2DownloadState.Completed &&
                File.Exists(path), "isolated WebView2 download");
            string record = File.ReadAllText(path);
            Check(record.Contains("ruletrace-app-check/2") && record.Contains("\"platform\": \"windows\"") &&
                !record.Contains("Practice") &&
                !record.Contains("25%") && !record.Contains("RTBEGIN"), "report scope");
            await host.Web.ExecuteScriptAsync("document.getElementById('acConfirmFile').click()");
            await Until(host, "document.getElementById('acPending').textContent===''", "confirmed file");
            host.Web.Reload();
            await Until(host, "document.getElementById('inboxMode')", "reload to fresh app");
            // Supply only our downloaded file, never the user's file picker.
            await host.Web.ExecuteScriptAsync(@"{
                const click=k=>document.querySelector('[data-act=""'+k+'""]').click();
                click('nav:kit');click('kit:handoff');
                const content=" + ProjectData.Json().Serialize(record) + @";
                const original=HTMLInputElement.prototype.click;
                HTMLInputElement.prototype.click=function(){
                    HTMLInputElement.prototype.click=original;
                    if(this.type!=='file')throw Error('file input expected');
                    const transfer=new DataTransfer();
                    transfer.items.add(new File([content],'practice.json',{type:'application/json'}));
                    this.files=transfer.files;this.dispatchEvent(new Event('change'));
                };
                click('kit:resumechecks');
            }");
            await Until(host, @"['V1','V2','V3'].every(id=>document.getElementById('ac-'+id)?.value==='PASS') &&
                document.getElementById('ac-platform').value==='windows' &&
                document.getElementById('ac-V4').value==='NOT_RUN' && !document.getElementById('acWitness').checked",
                "reopen the Windows report before V4");
            Console.WriteLine("WebView2 report download, reload, restore and unconfirmed attestations passed.");
        }

        private static void CatalogChecks()
        {
            string root = Path.Combine(Environment.CurrentDirectory, "test-catalog");
            var store = new ProjectWriter(root);
            Func<string,Dictionary<string,object>> create = name => new Dictionary<string,object> {
                { "op", "create" }, { "id", "" }, { "generation", 0 }, { "name", name }
            };
            var first = (Project)store.Apply(create("Test A"));
            var other = (Project)store.Apply(create("Test B"));
            var append = new Dictionary<string,object> {
                { "op", "append" }, { "id", "" }, { "generation", 0 }, { "name", "Test A" },
                { "title", "Fee" }, { "entry", "" }, { "state", "RULE" },
                { "summary", "未決済の注文だけを表示する" }, { "note", "" }, { "source", "DOC" }, { "date", "-" }
            };
            string locked = Path.Combine(root, first.id + ".rtp");
            byte[] before = File.ReadAllBytes(locked);
            using (File.Open(locked, FileMode.Open, FileAccess.Read, FileShare.None))
            {
                foreach (var op in new[] { create("TEST A"), append })
                {
                    try { store.Apply(op); throw new InvalidOperationException("created with unreadable name"); }
                    catch (ProjectError e) { Check(e.Code == "catalog", "explain incomplete project list"); }
                }
                append["id"] = other.id;
                append["generation"] = other.generation;
                append["name"] = "";
                store.Apply(append);
            }
            Check(File.ReadAllBytes(locked).SequenceEqual(before) && Directory.GetFiles(root, "*.rtp").Length == 2 &&
                store.Read(other.id).items.Count == 1, "no duplicate, keep readable project available");
            try { store.Apply(create("TEST A")); throw new InvalidOperationException("duplicate after retry"); }
            catch (ProjectError e) { Check(e.Code == "exists", "verify duplicate on retry"); }
            Check(((Project)store.Apply(create("Test C"))).name == "Test C", "retry with different name");
            Console.WriteLine("Unavailable project, duplicate prevention and recovery passed.");
        }

        private static async Task LegacyLabels(Host host, string root, Project original)
        {
            // Two isolated fixtures model a pair created by the earlier preview.
            string temp = Path.Combine(Environment.CurrentDirectory, "test-other");
            var old = (Project)new ProjectWriter(temp).Apply(new Dictionary<string,object> {
                { "op", "create" }, { "id", "" }, { "name", original.name }, { "generation", 0 }
            });
            File.Copy(Path.Combine(temp, old.id + ".rtp"), Path.Combine(root, old.id + ".rtp"));
            await host.Web.ExecuteScriptAsync(@"window.pick=k=>document.querySelector('[data-act^=""'+k+'""]').click();
                window.firstId='" + original.id + @"'; window.otherId='" + old.id + @"';
                window.identifies=(s,id)=>s.includes(id.slice(0,8))&&s.includes('Practice');
                window.bothVisible=(selector,key)=>[firstId,otherId].every(id=>
                    [...document.querySelectorAll(selector)].some(e=>e.getAttribute(key)?.endsWith(id)&&
                        identifies(e.innerText,id)));
                pick('nav:projects')");
            await Until(host,"bothVisible('.prList button','data-act')","duplicate names on initial list");
            await host.Web.ExecuteScriptAsync("pick('projects:pick:'+firstId)");
            await Until(host,"bothVisible('#prSelect option','value')","duplicate names on project selector");
            await host.Web.ExecuteScriptAsync("pick('projects:share:')");
            await Until(host, "identifies(document.querySelector('.prDestination')?.innerText||'',firstId)",
                "grant identifies selected project");
            await host.Web.ExecuteScriptAsync(@"pick('close');document.querySelector('[name=prInclude]').click();
                pick('projects:brief')");
            await Until(host, @"identifies(document.querySelector('.prDestination')?.innerText||'',firstId)&&
                !document.getElementById('prBrief').value.includes(firstId.slice(0,8))",
                "project label for review only");
            await host.Web.ExecuteScriptAsync("pick('close');pick('nav:inbox');pick('inbox:demo')");
            await Until(host, "document.getElementById('inboxResult')", "practice for duplicate destination");
            await host.Web.ExecuteScriptAsync("pick('inbox:keep:0')");
            await Until(host, "document.getElementById('prSwitch')", "select practice destination");
            await host.Web.ExecuteScriptAsync("document.getElementById('prSwitch').click()");
            await Until(host,"bothVisible('[data-target]','data-target')","duplicate names in destination list");
            await host.Web.ExecuteScriptAsync(@"document.querySelector('[data-target=""'+otherId+'""]').click()");
            await Until(host,"identifies(document.querySelector('.prDestination')?.innerText||'',otherId)",
                "distinguish final project before saving");
            await host.Web.ExecuteScriptAsync("pick('close')");
            Console.WriteLine("Legacy duplicate labels, destination, sharing and copied-brief scope passed.");
        }

        private static async Task SharingChecks()
        {
            string root = Path.Combine(Environment.CurrentDirectory, "test-sync");
            var writer = new ProjectWriter(root);
            var p = (Project)writer.Apply(new Dictionary<string,object> {
                { "op", "create" }, { "id", "" }, { "name", "Practice" }, { "generation", 0 }
            });
            foreach (string title in new[] { "Fee", "Limit" })
                p = (Project)writer.Apply(new Dictionary<string,object> {
                    { "op", "append" }, { "id", p.id }, { "generation", p.generation }, { "name", "" },
                    { "title", title }, { "entry", "" }, { "state", "RULE" }, { "summary", "25%" },
                    { "note", "" }, { "source", "DOC" }, { "date", "-" }
                });
            Action<int> grant = pos => {
                var now = writer.Read(p.id);
                writer.Apply(new Dictionary<string,object> {
                    { "op", "access" }, { "id", p.id }, { "generation", now.generation },
                    { "entry", now.items[pos].id }, { "version", 1 }, { "hours", 1 }
                });
            };
            int exitWarnings = 0;
            using (var host = new Host(Simulate, Path.Combine(Environment.CurrentDirectory, "sync-profile"), root,
                () => { ++exitWarnings; return false; }))
            {
                host.ShowInTaskbar = false;
                host.Opacity = 0;
                host.Show();
                await host.Initialize();
                await Until(host, "document.getElementById('inboxMode')", "second profile");
                await host.Web.ExecuteScriptAsync(@"window.actOn=k=>document.querySelector('[data-act^=""'+k+'""]').click();
                    window.returnToBoard=()=>{window.dispatchEvent(new Event('focus'));
                        document.dispatchEvent(new Event('visibilitychange'))};
                    actOn('nav:projects')");
                await Until(host, "document.querySelector('.prList')?.innerText.includes('共有中 0件')", "start private");
                grant(0);
                await host.Web.ExecuteScriptAsync("returnToBoard()");
                await Until(host, "document.querySelector('.prList')?.innerText.includes('共有中 1件')", "list on return");
                await host.Web.ExecuteScriptAsync("actOn('projects:pick:')");
                await Until(host, "document.querySelector('#prShared')?.innerText.includes('1件')", "open project");
                await host.Web.ExecuteScriptAsync(@"actOn('projects:edit:');
                    document.querySelector('#prText').value='Unfinished draft'");
                grant(1);
                await host.Web.ExecuteScriptAsync("returnToBoard()");
                await Task.Delay(150);
                Check(await host.Web.ExecuteScriptAsync("document.querySelector('#prText')?.value==='Unfinished draft'") == "true",
                    "refresh replaced a draft");
                await host.Web.ExecuteScriptAsync("actOn('close')");
                await Until(host, "document.querySelector('#prShared')?.innerText.includes('2件')", "refresh after dialog");
                await host.Web.ExecuteScriptAsync(@"window.delayNextStop=()=>{
                    const commit=projectData.commit;
                    window.releaseStop=null;
                    projectData.commit=async(...args)=>{
                        projectData.commit=commit;
                        const saved=await commit(...args);
                        await new Promise(resolve=>window.releaseStop=resolve);
                        return saved;
                    };
                    actOn('projects:stop:');
                };delayNextStop()");
                await Until(host, "window.releaseStop", "individual stop persisted, acknowledgement pending");
                await host.Web.ExecuteScriptAsync("actOn('nav:inbox'); actOn('nav:projects')");
                await Until(host, "document.querySelector('#prShared')?.hasAttribute('aria-busy')", "stop still pending after returning");
                await host.Web.ExecuteScriptAsync("releaseStop()");
                await Until(host, @"document.querySelector('#prShared')?.innerText.includes('1件') &&
                    document.querySelector('[data-act=""projects:reload""]:enabled') &&
                    document.querySelector('[data-act^=""projects:stop:""]:enabled')", "unlock unchanged project on completion");
                grant(writer.Read(p.id).items.FindIndex(e => e.until == 0));
                await host.Web.ExecuteScriptAsync("returnToBoard()");
                await Until(host, "document.querySelector('#prShared')?.innerText.includes('2件')", "both grants restored");
                await host.Web.ExecuteScriptAsync("actOn('projects:stop:')");
                await Until(host, @"document.querySelector('#prShared')?.innerText.includes('1件') &&
                    document.querySelector('#toast').textContent.includes('1件')", "individual stop with remaining count");
                Check(writer.Read(p.id).items.Count(e => e.Shared(ProjectData.Now)) == 1, "individual stop on disk");
                grant(writer.Read(p.id).items.FindIndex(e => e.until == 0));
                await host.Web.ExecuteScriptAsync("returnToBoard()");
                await Until(host, "document.querySelector('#prShared')?.innerText.includes('2件')", "external grant");
                // Delay only the first acknowledgement, after the real encrypted write.
                await host.Web.ExecuteScriptAsync("delayNextStop()");
                await Until(host, "window.releaseStop", "pending individual stop");
                Check(writer.Read(p.id).items.Count(e => e.Shared(ProjectData.Now)) == 1, "first stop persisted");
                await host.Web.ExecuteScriptAsync("actOn('projects:stopall');actOn('projects:stopall')");
                host.Close();
                Check(!host.IsDisposed && host.Visible, "closed before queued stop");
                host.Web.Reload();
                await Task.Delay(180);
                await host.Web.ExecuteScriptAsync("returnToBoard();releaseStop()");
                await Until(host, @"document.querySelector('#prShared')?.innerText.includes('0件') &&
                    !document.querySelector('[data-act=""projects:stopall""]')", "queued stop all");
                Check(writer.Read(p.id).items.All(e => e.until == 0), "stop all left active grants");
                grant(0);
                await host.Web.ExecuteScriptAsync("returnToBoard()");
                await Until(host, @"document.querySelector('#prShared')?.innerText.includes('1件') &&
                    document.querySelector('[data-act=""projects:stopall""]')", "zero to one after focus");
                grant(1);
                await host.Web.ExecuteScriptAsync("actOn('projects:stopall')");
                await Until(host, @"document.querySelector('#prShared')?.innerText.includes('2件') &&
                    document.querySelector('#toast').textContent.includes('確認できません') &&
                    document.getElementById('prStopWarning')", "stale stop not reported as success");
                await host.Web.ExecuteScriptAsync("actOn('projects:stopall')");
                await Until(host, "document.querySelector('#prShared')?.innerText.includes('0件')", "retry stop all");
                Check(writer.Read(p.id).items.All(e => e.until == 0), "retry left active grants");
                grant(0);
                await host.Web.ExecuteScriptAsync("returnToBoard()");
                await Until(host, @"document.querySelector('#prShared')?.innerText.includes('1件') &&
                    !document.getElementById('prStopWarning')", "old warning cleared after retry");
                await host.Web.ExecuteScriptAsync(@"{
                    const access=projectHandoff.access;
                    projectHandoff.access=()=>new Promise((_,reject)=>window.failStop=()=>{
                        projectHandoff.access=access;reject(Error('synthetic stop failure'))
                    });
                    actOn('projects:stopall');actOn('nav:inbox');
                    document.getElementById('toast').classList.remove('show');failStop();
                }");
                await Until(host, @"document.getElementById('inboxMode') &&
                    !document.getElementById('toast').classList.contains('show') &&
                    document.getElementById('prStopAlert')?.innerText.includes('1件') &&
                    !/Practice|Fee|Limit|25%/.test(document.getElementById('prStopAlert').innerText)",
                    "unconfirmed stop visible off the board without disclosing the project");
                await host.Web.ExecuteScriptAsync("actOn('nav:kit');actOn('lang')");
                await Until(host, "document.getElementById('prStopAlert')?.innerText.includes('1 project')",
                    "global warning survives navigation and translation");
                Check(host.Text.Contains("Check sharing"), "unconfirmed native title");
                var navigation = new TaskCompletionSource<bool>();
                host.Web.Settings.AreDefaultScriptDialogsEnabled = false;
                host.Web.ScriptDialogOpening += (sender,args) => args.Accept();
                host.Web.NavigationStarting += (sender,args) => navigation.TrySetResult(args.Cancel);
                host.Web.Reload();
                Check(await Task.WhenAny(navigation.Task, Task.Delay(5000)) == navigation.Task &&
                    await navigation.Task, "a page reload must not lose unresolved stop targets");
                host.Web.Settings.AreDefaultScriptDialogsEnabled = true;
                host.Close();
                Check(exitWarnings == 1 && !host.IsDisposed, "operator can cancel exit after an unverified stop");
                await host.Web.ExecuteScriptAsync("actOn('lang')");
                await host.Web.ExecuteScriptAsync(@"{
                    const ask=window.confirm;
                    window.confirm=()=>false;
                    document.querySelector('#prStopAlert button').click();
                    if(!document.querySelector('.kit'))throw Error('cancelled review left the current screen');
                    window.confirm=()=>true;
                    document.querySelector('#prStopAlert button').click();
                    window.confirm=ask;
                }");
                await Until(host, @"document.getElementById('prStopWarning') &&
                    document.querySelector('#prShared')?.innerText.includes('1件')", "show deferred warning in original project");
                await host.Web.ExecuteScriptAsync("actOn('projects:stopall')");
                await Until(host, @"document.querySelector('#prShared')?.innerText.includes('0件') &&
                    !document.getElementById('prStopWarning') && !document.getElementById('prStopAlert')",
                    "deferred stop recovered");
                Check(!host.Text.Contains("Check sharing"), "native warning resolved");
                await host.Web.ExecuteScriptAsync(@"{
                    const read=projectData.read;
                    projectData.read=async()=>{throw Error('synthetic read failure')};
                    window.dispatchEvent(new Event('focus'));
                    projectData.read=read;
                }");
                await Until(host, @"document.querySelector('[role=alert]')?.innerText.includes('共有が続いている可能性') &&
                    !document.querySelector('#prShared')", "read failure must not imply access stopped");
                await host.Web.ExecuteScriptAsync("actOn('projects:reload')");
                await Until(host, "document.querySelector('#prShared')?.innerText.includes('0件')", "recover failed refresh");
                await ReportChecks(host);
                await LegacyLabels(host, root, p);
                // Closing a WinForms host does not guarantee a browser unload
                // prompt. Protect even an all-NOT_RUN correction on this path.
                await host.Web.ExecuteScriptAsync(@"
                    pick('nav:kit');if(!document.getElementById('ac-I4'))pick('kit:handoff');
                    for(const id of ['V1','V2','V3']){
                        const field=document.getElementById('ac-'+id);
                        field.value='NOT_RUN';field.dispatchEvent(new Event('change',{bubbles:true}));
                    }");
                await Until(host,"document.getElementById('acPending')?.innerText.includes('未保存')",
                    "worksheet corrections pending on desktop");
                host.Close();
                Check(!host.IsDisposed && exitWarnings == 2, "protect unsaved worksheet when closing the app");
                await host.Web.ExecuteScriptAsync(@"{
                    const ask=window.confirm;window.confirm=()=>true;pick('kit:clearchecks');window.confirm=ask;
                }");
                await Until(host,"document.getElementById('acPending')?.innerText===''", "worksheet deliberately cleared");
                host.Close();
                Check(exitWarnings == 2 && host.IsDisposed, "no warning after confirmed clear");
            }
            Console.WriteLine("Project list, focus, edit preservation, pending stop, external changes and retry passed.");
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
            using (var host = new Host(Simulate, profile, Path.Combine(Environment.CurrentDirectory, "test-projects")))
            {
                host.ShowInTaskbar = false;
                host.Opacity = 0;
                host.Shown += async delegate {
                    try
                    {
                        GuardChecks();
                        CatalogChecks();
                        ReplacementChecks();
                        await RangeChecks(host);
                        await BrowserChecks(host);
                        await SharingChecks();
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
