using System.Text.Json;
using static AgentMeter.Windows.UiScale;

namespace AgentMeter.Windows;

internal sealed partial class MeterWindow
{
    void AddCodexReadNotice(JsonElement history)
    {
        var codex = GetValue(history, "Codex");
        var scan = GetValue(codex, "log_scan");
        if (scan.ValueKind != JsonValueKind.Object) return;
        string state = GetString(codex, "status", ""), reason = GetString(codex, "reason", "");
        string title, detail;
        string location = GetString(scan, "location", "") == "environment" ? "CODEX_HOME" : "默认 .codex 目录";
        int Count(string key) => GetValue(scan, key) is { ValueKind: JsonValueKind.Number } n && n.TryGetInt32(out int count) ? count : 0;
        int read = Count("rollouts_read"), skipped = Count("rollouts_skipped"), dirs = Count("directories_unreadable");
        if (reason == "codex_sessions_not_found")
        {
            // 已使用其他工具、且未指定 Codex 目录时，避免把未安装 Codex 当作异常。
            if (location != "CODEX_HOME" && history.EnumerateObject().Any(x => x.Name != "Codex" &&
                GetString(x.Value, "status", "") is "available" or "partial")) return;
            title = "未找到 Codex 日志目录";
            detail = $"请检查{(location == "CODEX_HOME" ? " CODEX_HOME 指向的目录" : location)}下的 sessions 或 archived_sessions。";
        }
        else if (state is "partial" or "unavailable" or "error")
        {
            title = read > 0 ? "Codex 日志只读到一部分" : "Codex 日志暂时无法读取";
            var counts = new List<string>();
            if (GetValue(scan, "rollouts_read").ValueKind == JsonValueKind.Number) counts.Add($"已读 {read} 份");
            if (skipped > 0) counts.Add($"{skipped} 份未读");
            if (dirs > 0) counts.Add($"{dirs} 个目录不可读");
            string hint = reason == "zstd_unavailable" ? "请完整解压便携包后重试。" :
                dirs > 0 ? "请检查目录读取权限。" : "请检查日志权限和文件完整性。";
            detail = counts.Count > 0 ? string.Join(" · ", counts) + "。 " + hint : hint;
        }
        else if (reason == "history_no_usage_records")
        {
            title = read == 0 ? "Codex 目录内没有日志" : "Codex 日志里还没有用量记录";
            detail = read == 0 ? "已检查会话和归档目录。完成一次 Codex 请求后刷新。" :
                $"已读 {read} 份日志，尚未发现 Token 计数。完成一次 Codex 请求后刷新。";
        }
        else
        {
            var totals = GetValue(GetValue(GetValue(GetValue(codex, "value"), "periods"), usagePeriod), "totals");
            string last = GetString(scan, "last_usage_day", "");
            if (usagePeriod == "all" || GetNumber(totals, "total_tokens") != 0 || last.Length == 0) return;
            title = $"{UsagePeriodLabel}没有 Codex 用量";
            detail = $"最近一次用量记录在 {last}（北京时间）。切换到「全部」可查看历史。";
        }

        var card = new RoundedCard(theme) { Name = "codex-read-notice", Height = S(98), Margin = Pad(0, 0, 0, 12), BackColor = Card };
        var heading = new Label { Name = "codex-read-title", Text = title, Font = tabRegular, ForeColor = Primary,
            Location = P(15, 10), Height = S(24), TextAlign = ContentAlignment.MiddleLeft, AutoEllipsis = true };
        var copy = new Button { Text = "复制目录", AccessibleName = "复制 Codex 日志根目录", FlatStyle = FlatStyle.Flat,
            Size = Sz(76, 26), Top = S(9), ForeColor = Accent, Cursor = Cursors.Hand };
        copy.FlatAppearance.BorderSize = 0;
        copy.Click += (_, _) =>
        {
            string? configured = Environment.GetEnvironmentVariable("CODEX_HOME");
            string path = string.IsNullOrEmpty(configured) ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".codex") : configured;
            try { Clipboard.SetText(Path.GetFullPath(path)); copy.Text = "已复制"; }
            catch (Exception ex) when (ex is System.Runtime.InteropServices.ExternalException or ArgumentException or IOException or NotSupportedException)
            { copy.Text = "复制失败"; }
        };
        var body = new Label { Name = "codex-read-detail", Text = detail, ForeColor = Muted, Location = P(15, 40), Height = S(50) };
        card.Resize += (_, _) =>
        {
            copy.Left = card.ClientSize.Width - copy.Width - S(9);
            heading.Width = Math.Max(1, copy.Left - heading.Left - S(4));
            body.Width = Math.Max(1, card.ClientSize.Width - S(30));
        };
        card.Controls.AddRange([heading, body, copy]);
        StyleCard(card);
        content.Controls.Add(card);
    }

    // 临时小计只属于窗口，完整快照仍由历史采集结束时一次提交。
    (long Today, long Week, int Read, int Total)? recentCodex;
    (Label Today, Label Week, Label Progress)? scanLabels;

    void ShowRecentCodex(JsonElement data)
    {
        if (data.ValueKind != JsonValueKind.Object ||
            !data.TryGetProperty("today", out var today) || !today.TryGetInt64(out long t) ||
            !data.TryGetProperty("week", out var week) || !week.TryGetInt64(out long w) ||
            !data.TryGetProperty("read", out var read) || !read.TryGetInt32(out int r) ||
            !data.TryGetProperty("total", out var total) || !total.TryGetInt32(out int n) ||
            t < 0 || t > w || r < 1 || r > n) return;
        recentCodex = (t, w, r, n);
        UpdateScanLabels();
    }

    void UpdateScanLabels()
    {
        if (recentCodex is not { } sample || scanLabels is not { } labels || labels.Today.IsDisposed) return;
        labels.Today.Text = FormatNumber(sample.Today);
        labels.Week.Text = FormatNumber(sample.Week);
        labels.Progress.Text = $"已读 {sample.Read}/{sample.Total} 份日志  ·  " +
            (sample.Read == sample.Total ? "正在汇总完整账本" : "正在补齐历史用量");
    }

    void AddHistoryScanCard()
    {
        var card = new RoundedCard(theme) { Name = "history-scan", Height = S(132), Margin = Pad(0, 0, 0, 12), BackColor = Card };
        Label Caption(string text, int top) => new() { Text = text, Location = P(16, top), ForeColor = Muted, AutoSize = true };
        Label Number() => new() { Text = "—", Location = P(15, 57), ForeColor = Primary,
            Font = new Font(Font.FontFamily, 15, FontStyle.Bold), AutoSize = true };
        var title = Caption("Codex · 已读会话小计", 10);
        var dayCaption = Caption("今日 Token", 37);
        var weekCaption = Caption("近 7 天 Token", 37);
        var day = Number();
        var week = Number();
        var detail = Caption("正在查找最近更新的会话…", 102);
        card.Resize += (_, _) => weekCaption.Left = week.Left = card.ClientSize.Width / 2;
        card.Controls.AddRange([title, dayCaption, day, weekCaption, week, detail]);
        StyleCard(card);
        content.Controls.Add(card);
        scanLabels = (day, week, detail);
        UpdateScanLabels();
    }
}
