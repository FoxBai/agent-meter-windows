using System.Text.Json;
using static AgentMeter.Windows.UiScale;

namespace AgentMeter.Windows;

internal sealed partial class MeterWindow
{
    // 临时小计只属于窗口，完整快照仍由历史采集结束时一次提交。
    (long Today, long Week, int Read, int Total)? recentCodex;
    (Label Title, Label Value, Label Detail)? scanLabels;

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
        if (recentCodex is not { } sample || scanLabels is not { } labels || labels.Title.IsDisposed) return;
        labels.Title.Text = "Codex · 已读会话小计";
        labels.Value.Text = $"今日 {FormatNumber(sample.Today)} Token";
        labels.Detail.Text = $"近 7 天 {FormatNumber(sample.Week)} Token  ·  已读 {sample.Read}/{sample.Total} 份日志";
    }

    void AddHistoryScanCard()
    {
        var card = new RoundedCard(theme) { Name = "history-scan", Height = S(95), Margin = Pad(0, 0, 0, 12), BackColor = Card };
        var title = new Label { Text = "本机用量", Location = P(15, 11), ForeColor = Muted, AutoSize = true };
        var value = new Label { Text = "正在读取本机记录…", Location = P(14, 31), ForeColor = Primary,
            Font = new Font(Font.FontFamily, 14, FontStyle.Bold), AutoSize = true };
        var detail = new Label { Text = "先读最近更新的 Codex 会话，再汇总完整账本", Location = P(16, 67), ForeColor = Muted, AutoSize = true };
        card.Controls.AddRange([title, value, detail]);
        StyleCard(card);
        content.Controls.Add(card);
        scanLabels = (title, value, detail);
        UpdateScanLabels();
    }
}
