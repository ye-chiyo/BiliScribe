Add-Type -AssemblyName System.Speech
$fixtureDir = Join-Path $PSScriptRoot 'synthetic-audio'
New-Item -ItemType Directory -Path $fixtureDir -Force | Out-Null
$sentences = @(
    @{id='clear'; text='请先检查字幕属于哪个视频，再选择需要的语言，最后导出文本文件。'},
    @{id='terms'; text='本地语音识别需要加载模型，缓存命中可以减少网络请求，临时音频应在任务结束后清理。'},
    @{id='numbers'; text='今天下午三点十五分开始测试，一共处理十条记录，第二个任务耗时二十五秒。'}
)
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$speaker.SelectVoice('Microsoft Huihui Desktop')
$speaker.Rate = 0
try {
    foreach ($entry in $sentences) {
        $wavePath = Join-Path $fixtureDir ($entry.id + '.wav')
        $speaker.SetOutputToWaveFile($wavePath)
        $speaker.Speak($entry.text)
        $speaker.SetOutputToNull()
    }
} finally { $speaker.Dispose() }
$manifest = @{source='Windows local TTS'; voice='Microsoft Huihui Desktop'; samples=$sentences}
$json = $manifest | ConvertTo-Json -Depth 5
[IO.File]::WriteAllText((Join-Path $fixtureDir 'manifest.json'), $json, (New-Object Text.UTF8Encoding($false)))
