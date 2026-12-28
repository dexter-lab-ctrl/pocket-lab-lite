using Microsoft.Windows.AppNotifications;
using Microsoft.Windows.AppNotifications.Builder;
using Microsoft.Win32;
using System.Diagnostics;
using System.Security.Principal;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

internal static class Program
{
    const string Title = "Pocket Lab Lite Storage Watch";
    const string Registration = @"Software\PocketLabLite\StorageWatch";
    static readonly Dictionary<string, string> Messages = new() {
        ["critical"] = "Storage needs attention. Review Storage Watch alerts.",
        ["warning"] = "New storage warning. Review Storage Watch alerts.",
        ["recovery"] = "Storage recovery recorded. Review Storage Watch history.",
        ["test"] = "Local notification test. No storage action."
    };

    static (string Id, string Body) Read()
    {
        using var input = Console.OpenStandardInput();
        byte[] bytes = new byte[513];
        int length = input.ReadAtLeast(bytes, bytes.Length, throwOnEndOfStream: false);
        if (length > 512) throw new InvalidDataException();
        using var document = JsonDocument.Parse(bytes.AsMemory(0, length));
        var root = document.RootElement;
        string id = root.GetProperty("id").GetString()!;
        string level = root.GetProperty("severity").GetString()!;
        if (!Regex.IsMatch(id, @"\A[a-f0-9]{64}\z") || !Messages.TryGetValue(level, out string? body))
            throw new InvalidDataException();
        // Exact canonical bytes reject duplicate fields, extra arguments and alternate encodings.
        var expected = JsonSerializer.SerializeToUtf8Bytes(new { body, id, severity = level, title = Title, version = 1 });
        if (!expected.AsSpan().SequenceEqual(bytes.AsSpan(0, length))) throw new InvalidDataException();
        return (id, body);
    }

    static string Run(string action)
    {
        if (action == "validate") { Read(); return "valid"; }
        if (action is not ("send" or "status" or "register" or "unregister")) return "unavailable";
        if (!Environment.UserInteractive || Process.GetCurrentProcess().SessionId == 0 ||
            new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator) ||
            !AppNotificationManager.IsSupported()) return "unavailable";
        var manager = AppNotificationManager.Default;
        if (action == "unregister") {
            manager.UnregisterAll();
            using var marker = Registry.CurrentUser.OpenSubKey(Registration, writable: true);
            marker?.DeleteValue("Helper", false);
            return "unregistered";
        }
        if (action != "register") {
            using var key = Registry.CurrentUser.OpenSubKey(Registration);
            if (key?.GetValue("Helper") as string != Environment.ProcessPath) return "unavailable";
            if (manager.Setting != AppNotificationSetting.Enabled) return "denied";
            if (action == "status") return "ready";
        }
        var message = action == "send" ? Read() : (Id: "", Body: "");
        manager.NotificationInvoked += (_, _) => { };
        manager.Register();
        if (action == "register") {
            using var key = Registry.CurrentUser.CreateSubKey(Registration);
            key.SetValue("Helper", Environment.ProcessPath!);
            return "registered";
        }
        // Keep the unpackaged app registration alive until the explicit
        // unregister action. Tearing it down immediately after Show can leave
        // the brokered notification accepted but never presented by Windows.
        var note = new AppNotificationBuilder().AddText(Title).AddText(message.Body).BuildNotification();
        note.Tag = message.Id[..16];
        note.Group = "StorageWatch";
        note.Expiration = DateTimeOffset.Now.AddHours(1);
        manager.Show(note);
        return note.Id == 0 ? "uncertain" : "accepted_by_adapter";
    }

    [STAThread]
    static int Main(string[] args)
    {
        string action = args.Length == 1 ? args[0] : "";
        string outcome;
        try { outcome = Run(action); }
        catch { outcome = action == "send" ? "uncertain" : "failed"; }
        Console.Write(JsonSerializer.Serialize(new { version = 1, status = outcome }));
        return 0;
    }
}
