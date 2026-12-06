# 广西移动 IPTV · GitHub 自动更新（频道 + 节目单）

一个放在 GitHub 上的小项目：每 6 小时自动去广西移动官方接口抓频道表和节目单，生成 `channels.m3u` 和 `epg.xml`，提交到仓库，并通过 GitHub Pages 发布成两个可以直接订阅的网址。

以后你的播放器和电脑版工具都从这两个网址取数据，不用再依赖任何第三方 EPG 网站。全程不需要装任何软件、不需要买服务器，GitHub 免费额度足够用。

## 一、订阅地址

- 频道：`https://sosshal.github.io/gx-iptv/channels.m3u`
- 节目：`https://sosshal.github.io/gx-iptv/epg.xml`

## 二、项目结构

| 文件 | 作用 |
|---|---|
| `generate.py` | 抓取和生成脚本（核心，纯标准库） |
| `.github/workflows/update.yml` | 定时自动更新配置 |
| `.gitignore` | 忽略临时文件 |
| `README.md` | 本说明 |
| `channels.m3u` | 自动生成的频道表 |
| `epg.xml` | 自动生成的节目单 |

## 三、数据来源

全部来自广西移动易视腾官方接口：

- `getChannels.shtml` → 频道表（279 个有效频道，四类分组）
- `getNewPrograms.shtml` → 当前正在播出的节目

官方接口只提供「当前正在播出」的节目，不提供未来几天的节目表，所以 `epg.xml` 每个频道是一条当前节目。

## 四、自动更新

每 6 小时（北京时间 08/14/20/02）自动运行，有变化才提交。也可在 Actions 页面手动点 Run workflow。脚本设有安全阈值：有效频道少于 20 个拒绝覆盖；节目抓取失败保留上一次的 epg.xml。

## 五、在播放器里用

- 播放列表地址填 `https://sosshal.github.io/gx-iptv/channels.m3u`
- 电子节目单（EPG/XMLTV）地址填 `https://sosshal.github.io/gx-iptv/epg.xml`

播放仍需在广西移动网络内（运营商内网 CDN 限制）。

## 声明

本项目仅用于个人家庭学习研究，播放地址属于运营商内网资源，请勿商用或二次分发。
