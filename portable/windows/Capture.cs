// Read a single marked answer. No keystrokes, clipboard, window titles,
// screenshots, background-window enumeration, or Microsoft 365 credentials.
using System;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Automation;
using System.Windows.Automation.Text;

namespace RuleTrace
{
    internal sealed class Capture
    {
        internal const string Family = "Microsoft.MicrosoftOfficeHub_8wekyb3d8bbwe";
        internal const int Limit = 40000;
        private const int QueryLimitedInformation = 0x1000;
        private const int InsufficientBuffer = 122;
        private static readonly Regex Frame = new Regex(
            @"\ARTBEGIN-([A-F0-9]{12})[ \t*`]*[\r\n\u2028\u2029].*[\r\n\u2028\u2029][ \t*`]*RTEND-\1\z",
            RegexOptions.Singleline | RegexOptions.CultureInvariant);
        private readonly Func<IntPtr> foreground;
        private readonly Func<IntPtr, string> family;
        private readonly Func<IntPtr, string, CancellationToken, string> search;

        internal Capture() : this(GetForegroundWindow, PackageFamily) { }

        // The test executable uses synthetic functions for all three operations.
        internal Capture(Func<IntPtr> foreground, Func<IntPtr, string> family,
            Func<IntPtr, string, CancellationToken, string> search = null)
        {
            this.foreground = foreground;
            this.family = family;
            this.search = search ?? ReadDocument;
        }

        internal string TryOnce(string id, CancellationToken token)
        {
            token.ThrowIfCancellationRequested();
            IntPtr handle = foreground();
            if (handle == IntPtr.Zero || family(handle) != Family || handle != foreground()) return null;
            token.ThrowIfCancellationRequested();
            string result = search(handle, id, token);
            token.ThrowIfCancellationRequested();
            if (result == null || result.Length > Limit || handle != foreground() || family(handle) != Family)
                return null;
            // The request also mentions the two markers, embedded in prose.
            // Only a reply has them on separate lines. JS validates every row.
            Match match = Frame.Match(result);
            return match.Success && match.Groups[1].Value == id ? result : null;
        }

        internal async Task<string> WaitForReply(string id, CancellationToken token)
        {
            // Always called on a worker thread. Do not queue overlapping UIA reads.
            while (true)
            {
                await Task.Delay(1000, token).ConfigureAwait(false);
                try
                {
                    string result = TryOnce(id, token);
                    if (result != null) return result;
                }
                catch (ElementNotAvailableException) { } // A view was replaced while rendering.
                catch (COMException) { } // A provider can be temporarily unavailable.
            }
        }

        private string ReadDocument(IntPtr handle, string id, CancellationToken token)
        {
            AutomationElement window = AutomationElement.FromHandle(handle);
            if (window == null) return null;
            var filter = new AndCondition(
                new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Document),
                new PropertyCondition(AutomationElement.IsOffscreenProperty, false),
                new PropertyCondition(AutomationElement.IsPasswordProperty, false));
            var documents = window.FindAll(TreeScope.Descendants, filter);
            foreach (AutomationElement element in documents)
            {
                token.ThrowIfCancellationRequested();
                if (handle != foreground() || family(handle) != Family) return null;
                object pattern;
                if (!element.TryGetCurrentPattern(TextPattern.Pattern, out pattern)) continue;
                var provider = (TextPattern)pattern;
                Func<bool> active = () => handle == foreground() && family(handle) == Family;
                string text = FindReply(provider.DocumentRange, id, token, active);
                token.ThrowIfCancellationRequested();
                if (text == null && active() && provider.DocumentRange.FindText("RTEND-" + id, true, false) != null)
                    text = FromTextBlocks(element, provider, id, token, active);
                if (text != null) return text;
            }
            return null;
        }

        // WebView2 can report incorrect document-wide FindText offsets when
        // there are other controls in the document. Search individual text
        // ranges without fetching their names, surrounding prose or form values.
        private static string FromTextBlocks(AutomationElement document, TextPattern provider,
            string id, CancellationToken token, Func<bool> active)
        {
            token.ThrowIfCancellationRequested();
            if (!active()) return null;
            var blocks = document.FindAll(TreeScope.Descendants, new AndCondition(
                new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text),
                new PropertyCondition(AutomationElement.IsPasswordProperty, false)));
            TextPatternRange end = null;
            for (int index = blocks.Count - 1; index >= Math.Max(0, blocks.Count - 128); index--)
            {
                token.ThrowIfCancellationRequested();
                if (!active()) return null;
                TextPatternRange block;
                try { block = provider.RangeFromChild(blocks[index]); }
                catch (ArgumentException) { continue; }
                catch (InvalidOperationException) { continue; }
                if (block == null) continue;
                if (end == null) end = block.FindText("RTEND-" + id, true, false);
                if (end == null) continue;
                var begin = block.FindText("RTBEGIN-" + id, true, false);
                if (begin != null) return BetweenMarkers(begin, end, id, token, active);
            }
            return null;
        }

        internal static string FindReply(TextPatternRange document, string id, CancellationToken token,
            Func<bool> stillForeground)
        {
            // Searching backwards avoids the marker embedded in the user's prompt.
            // Never use GetText(-1) or read text outside the marked range.
            TextPatternRange begin = document.FindText("RTBEGIN-" + id, true, false);
            if (begin == null) return null;
            token.ThrowIfCancellationRequested();
            TextPatternRange end = document.FindText("RTEND-" + id, true, false);
            return BetweenMarkers(begin, end, id, token, stillForeground);
        }

        private static string BetweenMarkers(TextPatternRange begin, TextPatternRange end, string id,
            CancellationToken token, Func<bool> stillForeground)
        {
            if (end == null || begin.CompareEndpoints(TextPatternRangeEndpoint.End, end,
                    TextPatternRangeEndpoint.Start) > 0) return null;
            // Fail closed on a displaced range before asking the provider for text.
            if (begin.FindText("RTBEGIN-" + id, false, false) == null ||
                end.FindText("RTEND-" + id, false, false) == null) return null;
            // A truncated reply with only an end marker must not combine with
            // the beginning of the request. The intervening region would
            // contain at least one additional marker.
            var inside = begin.Clone();
            inside.MoveEndpointByRange(TextPatternRangeEndpoint.End, end, TextPatternRangeEndpoint.Start);
            inside.MoveEndpointByRange(TextPatternRangeEndpoint.Start, begin, TextPatternRangeEndpoint.End);
            if (inside.FindText("RTBEGIN-", false, true) != null ||
                inside.FindText("RTEND-", false, true) != null) return null;
            begin.MoveEndpointByRange(TextPatternRangeEndpoint.End, end, TextPatternRangeEndpoint.End);
            token.ThrowIfCancellationRequested();
            if (!stillForeground()) return null;
            token.ThrowIfCancellationRequested();
            string candidate = begin.GetText(Limit + 1);
            return candidate != null && candidate.Length <= Limit && Frame.IsMatch(candidate) ? candidate : null;
        }

        private static string PackageFamily(IntPtr window)
        {
            uint pid;
            if (GetWindowThreadProcessId(window, out pid) == 0 || pid == 0) return null;
            IntPtr process = OpenProcess(QueryLimitedInformation, false, pid);
            if (process == IntPtr.Zero) return null;
            try
            {
                uint length = 0;
                if (GetPackageFamilyName(process, ref length, null) != InsufficientBuffer ||
                    length < 2 || length > 256) return null;
                var buffer = new StringBuilder((int)length);
                return GetPackageFamilyName(process, ref length, buffer) == 0 ? buffer.ToString() : null;
            }
            finally { CloseHandle(process); }
        }

        [DllImport("user32.dll")] private static extern IntPtr GetForegroundWindow();
        [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr window, out uint pid);
        [DllImport("kernel32.dll")] private static extern IntPtr OpenProcess(int access, bool inherit, uint pid);
        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
        private static extern int GetPackageFamilyName(IntPtr process, ref uint length, StringBuilder name);
        [DllImport("kernel32.dll")] private static extern bool CloseHandle(IntPtr handle);
    }
}
