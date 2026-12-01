using System.Text.Json;
using static AgentMeter.Windows.UiScale;

namespace AgentMeter.Windows;

internal sealed partial class MeterWindow
{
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
