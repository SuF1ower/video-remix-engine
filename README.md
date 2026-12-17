# Video Remix Engine

轻量级本地离线竖屏短视频混剪引擎（`1080×1920 @ 30fps`）：用一份声明式 JSON 配置完成**多片段裁剪变速拼接 + 横屏自动模糊铺底 + ASS 动效高亮字幕 + 矢量花字/贴纸特效 + 内置合成音效/自动闪避 BGM + `-16 LUFS` 响度母带 + 预览抽帧**。

- **零云端依赖**：音效由 NumPy 本地合成，花字贴纸由 `@resvg/resvg-js` 本地矢量绘制，不调用任何付费 API。
- **不挑显卡**：自动试探 NVENC / `overlay_cuda`，不支持时自动回退纯 CPU（`libx264`），普通办公本渲染一条 35 秒 1080p 成片约 10–12 秒。
- **可选合规词表**：违禁词/素材黑名单外置为 JSON（见 `rules/qianchuan.json`），默认不启用，按需挂载。

---

## 一、环境准备

1. **Python 3.10+**（推荐 3.13）
2. **Node.js 18+**
3. **FFmpeg & ffprobe**（需带 `libass` 支持，并加入系统 `PATH`）
4. **中文字体**：Windows 默认使用系统自带 `Microsoft YaHei` / `SimSun` / `KaiTi`；macOS 或 Linux 可通过环境变量覆盖：
   ```bash
   export VRE_FONT_SANS="PingFang SC"
   export VRE_FONT_SERIF="Songti SC"
   export VRE_FONT_KAI="Kaiti SC"
   ```

安装依赖：

```bash
pip install -r requirements.txt
npm ci
```

---

## 二、30 秒跑通示例

先生成两段无版权测试视频（1 段竖屏 + 1 段横屏），再渲染示例配置：

```bash
python examples/make_demo_media.py
python src/render.py examples/demo.json
```

成片会输出到 `examples/out/demo.mp4`，预览抽帧在 `examples/out/previews/`。

也支持自定义输出路径或批量渲染：

```bash
# 单条指定输出文件
python src/render.py my_recipe.json -o out/my_video.mp4

# 多条批量输出到目录
python src/render.py recipes/*.json -o out/

# 跳过 -16 LUFS 母带或跳过预览抽帧
python src/render.py my_recipe.json --no-master --no-preview
```

运行单元测试：

```bash
python -B -m unittest discover -s tests -v
```

---

## 三、JSON 配置说明

路径默认相对于当前 manifest JSON 所在目录（也支持绝对路径）：

```json
{
  "style": "bold",
  "rules": ["qianchuan"],
  "segments": [
    {"source": "media/clip1.mp4", "start": 0.0, "end": 5.0, "speed": 1.2, "gain_db": 0, "mute": false},
    {"source": "media/clip2.mp4", "start": 2.0, "end": 6.5, "speed": 1.0}
  ],
  "captions": [
    {"start": 0.0, "end": 2.2, "text": "重点词会自动放大变色", "accent": "放大变色", "effect": "bounce", "color": "yellow", "y": 1490}
  ],
  "overlays": [
    {"kind": "callout_tag", "text": "花字贴纸", "variant": "variety_3d", "start": 0.3, "end": 2.0, "x": 540, "y": 1180, "w": 620, "h": 180, "size": 70, "motion": "rise"},
    {"kind": "price", "text": "到手99元", "start": 2.3, "end": 4.5, "x": 540, "y": 1180, "w": 680, "h": 240, "size": 82, "motion": "pulse"},
    {"kind": "live_pill", "text": "正在直播中", "line": "点击进入直播间", "start": 0.0, "end": 8.0, "x": 540, "y": 1690, "w": 920, "h": 110, "motion": "still"}
  ],
  "sounds": [
    {"kind": "pop", "start": 0.3, "db": -12},
    {"kind": "coin_shower", "start": 2.3, "db": -12}
  ],
  "zoom": [[2.3, 4.3, 1.08]],
  "bgm": -21,
  "preview": [1.0, 3.0, 6.0]
}
```

### 字段速查

| 字段 | 说明 |
|---|---|
| `style` | `"bold"`（粗体综艺风，默认）或 `"serif"`（衬线清透风） |
| `segments` | 片段列表：`source`、`start`、`end`（秒）、可选 `speed`（`0.5–2.0`）、`gain_db`（`-60..6`）、`mute`；单源片也可直接写 `source` + 可选 `spans` |
| `captions` | `start`/`end`、`text`、`accent`（高亮子串）、`effect`（`cut` / `bounce` / `wipe` / `title`）、`color`（`yellow` / `pink` / `gold` / `rose` / `lemon` / `red` / `orange`）、`y`、`size` |
| `overlays` | `x`/`y` 为中心坐标，`w`/`h` 须为偶数像素；`motion` 可选 `still` / `rise` / `pulse` / `slide` / `fall`；支持 `auto_y: true` 自动避让原生画面文字与字幕 |
| `overlays[].kind` | `callout_tag`（6 种综艺样式 `variant`: `ribbon_pink` / `bubble_talk` / `variety_3d` / `stamp_alert` / `memo_tape` / `bar_neon`）、`price`、`blast`、`banner`、`word`、`pill`、`live`、`live_pill`、`cta_live`、`science_frame`、`coin_rain`、`confetti_burst`、`speed_lines`、`plus_one`、`comment_card`、`arrow`、`rays`、`glitter`、`haze`、`laundry`、`strip`、`tv_bars` |
| `sounds` | `start`（秒）、`db`（`-30..-6` dBFS）、`kind` 内置：`pop` / `ding` / `boom` / `whoosh` / `cash` / `choir` / `triple_ping` / `coin_shower` / `confetti` / `tv_bars`；也可用 `wav` 引用 `assets/sfx/<name>.wav` |
| `bgm` | 可选内置轻快配乐电平（`-30..-12` dBFS），有人声时自动闪避 |
| `zoom` | 画面节拍缩放：`[[start, end, scale], ...]`（`scale` 范围 `0.5–1.5`，不重叠） |
| `rules` | 可选违禁词规则名列表（如 `["qianchuan"]` 对应 `rules/qianchuan.json`，也可传自定义 JSON 路径） |

---

## 四、目录结构

```text
video-remix-engine/
├── src/
│   ├── render.py            # CLI 入口
│   ├── engine.py            # 通用校验与渲染编排
│   ├── clip_cutter.py       # 裁剪、变速、横屏模糊铺底、-16 LUFS 母带
│   ├── ass_builder.py       # ASS 字幕与动效生成
│   ├── overlay_renderer.mjs # 矢量贴纸/特效渲染（@resvg/resvg-js）
│   ├── variety_overlays.mjs # 6 套综艺花字样式
│   ├── layout_guard.py      # 自动避让原生画面文字的安全区计算
│   ├── audio_mixer.py       # 合成音效、自动闪避 BGM 与限峰混音
│   └── video_composer.py    # FFmpeg 合成与 GPU/CPU 自动回退
├── rules/
│   └── qianchuan.json       # 可选审核词表示例
├── examples/
│   ├── make_demo_media.py   # 无版权测试素材生成脚本
│   └── demo.json            # 示例配方
├── tests/
│   └── test_engine.py       # 单元测试与端到端渲染测试
├── package.json
├── package-lock.json
├── requirements.txt
└── LICENSE
```
