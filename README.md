# 广西移动 IPTV · GitHub 自动更新（频道 + 节目单）

一个放在 GitHub 上的小项目：**每 6 小时自动去广西移动官方接口抓频道表和节目单，生成 `channels.m3u` 和 `epg.xml`，提交到仓库并发布到 Releases。**

以后你的播放器和电脑版工具都从 Releases 的固定地址取数据，不用再依赖任何第三方 EPG 网站，也不用开启 GitHub Pages。

全程不需要装任何软件、不需要买服务器，GitHub 免费额度足够用。

---

## 一、订阅地址（就这两个）

把 `sosshal` 换成你自己的用户名即可：

```
频道订阅地址：https://github.com/sosshal/gx-iptv/releases/latest/download/channels.m3u
节目订阅地址：https://github.com/sosshal/gx-iptv/releases/latest/download/epg.xml
```

这两个地址固定不变，每次工作流跑完会自动换成新文件。播放器、酷9、电脑版工具都填这两个。

> 如果你另外开启了 GitHub Pages，也可以用 `https://sosshal.github.io/gx-iptv/channels.m3u` 和 `.../epg.xml`，但不是必须的。

---

## 二、项目结构

| 文件 | 作用 |
|---|---|
| `generate.py` | 抓取和生成脚本（核心，纯标准库） |
| `.github/workflows/update.yml` | 定时自动更新并发布到 Releases |
| `.gitignore` | 忽略临时文件 |
| `README.md` | 本说明 |
| `channels.m3u` | 自动生成的频道表（仓库副本） |
| `epg.xml` | 自动生成的节目单（仓库副本） |

## 三、数据来源

全部来自广西移动易视腾官方接口：

- `getChannels.shtml` → 频道表（279 个有效频道，四类分组）
- `getNewPrograms.shtml` → 当前正在播出的节目

官方接口只提供「当前正在播出」的节目，不提供未来几天的节目表，所以 `epg.xml` 每个频道是一条当前节目。

## 四、自动更新怎么工作的

- 每 6 小时（北京时间 08/14/20/02）自动运行，也可在 Actions 页面手动点 **Run workflow**。
- 每次运行：抓取 → 生成 → 有变化才提交到仓库 → **把 `channels.m3u`、`epg.xml` 上传为 Releases 附件**（固定 tag `iptv-latest`，重复运行会覆盖旧附件）。
- 安全阈值：有效频道少于 20 个拒绝覆盖；节目抓取失败保留上一次的 `epg.xml`。
- 免费仓库连续 60 天没有任何提交，GitHub 会暂停定时任务；手动跑一次或改点东西就会恢复。

## 五、在播放器里用

- 播放列表 / 频道源填：`https://github.com/sosshal/gx-iptv/releases/latest/download/channels.m3u`
- 电子节目单（EPG / XMLTV）填：`https://github.com/sosshal/gx-iptv/releases/latest/download/epg.xml`
- 播放仍需在广西移动网络内（运营商内网 CDN 限制）。

电脑版工具同样支持订阅模式：设置里把频道 API、EPG 接口、写进 M3U 的 EPG 地址都改成上面两个 Releases 地址即可。

## 声明

本项目仅用于个人家庭学习研究，播放地址属于运营商内网资源，请勿商用或二次分发。
