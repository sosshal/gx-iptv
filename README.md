# 广西移动 IPTV · GitHub 自动更新（频道 + 节目单）

一个放在 GitHub 上的小项目：**每天自动抓频道表、每 30 分钟刷新当前节目，生成 `channels.m3u` 和 `epg.xml`，提交到仓库并发布到 Releases。**

以后你的播放器和电脑版工具都从 Releases 的固定地址取数据，不用再依赖任何第三方 EPG 网站，也不用开启 GitHub Pages。

全程不需要装任何软件、不需要买服务器，GitHub 免费额度足够用。

---

## 一、订阅地址（三种线路，任选）

把 `sosshal` 换成你自己的用户名即可。GitHub 在国内有时不稳定，所以同时提供三种线路：

```
1. raw 直链（推荐先试）
频道：https://raw.githubusercontent.com/sosshal/gx-iptv/main/channels.m3u
节目：https://raw.githubusercontent.com/sosshal/gx-iptv/main/epg.xml

2. Releases 附件
频道：https://github.com/sosshal/gx-iptv/releases/latest/download/channels.m3u
节目：https://github.com/sosshal/gx-iptv/releases/latest/download/epg.xml

3. 代理（raw 被墙时用）
频道：https://gh-proxy.com/https://raw.githubusercontent.com/sosshal/gx-iptv/main/channels.m3u
节目：https://gh-proxy.com/https://raw.githubusercontent.com/sosshal/gx-iptv/main/epg.xml
```

三个地址内容一样，每次工作流跑完都会更新。做好的酷9 APK 里已经内置了这三条线路，在「列表配置 / 列表订阅」里可以切换。

> 注意：GitHub 的 CDN 偶尔会缓存几分钟旧内容，如果刚更新后看到旧数据，等一会儿或换另一条线路即可。

---

## 二、项目结构

| 文件 | 作用 |
|---|---|
| `generate.py` | 频道 + 节目生成脚本（核心，纯标准库） |
| `generate_epg.py` | 只刷新节目单的脚本 |
| `.github/workflows/update.yml` | 每天更新频道表并发布 Releases |
| `.github/workflows/update-epg.yml` | 每 30 分钟刷新节目单 |
| `.gitignore` | 忽略临时文件 |
| `README.md` | 本说明 |
| `channels.m3u` | 自动生成的频道表（仓库副本） |
| `epg.xml` | 自动生成的节目单（仓库副本） |

## 三、数据来源

全部来自广西移动易视腾官方接口：

- `getChannels.shtml` → 频道表（279 个有效频道，四类分组）
- `getNewPrograms.shtml` → 当前正在播出的节目

官方接口只提供「当前正在播出」的节目，不提供未来几天的节目表，所以 `epg.xml` 每个频道是一条当前节目。

### 频道排序规则

生成的 `channels.m3u` 按以下顺序排列（`#EXTGRP` 和 `group-title` 仍保持四大类）：

- **央视**：按频道号数字升序，`4K` / `8K` / 高清版跟同号频道排在一起；CGTN、中国国际电视台等无编号频道放最后。
- **卫视**：港台（凤凰等）→ 广西 → 广东（含深圳 / 珠江 / 南方）→ 其他省份按常用重要程度排序。
- **广西本地**：广西级频道在前，之后按地级市（南宁、柳州、桂林、北海……崇左）聚拢，同一地级市的频道排在一起。
- **特色频道**：按少儿卡通、教育、电影剧场、纪实纪录、体育竞技、综艺生活、购物、其他分类聚拢。

排序表写在 `generate.py` 的 `_SAT_PROV` / `_CITIES` / `_FEATURE_CATS` 常量里，想调整顺序直接改这几个表即可。

## 四、自动更新怎么工作的

- **频道表**：每天北京时间 08:00 更新一次（由 `update.yml` 负责），也可手动点 **Run workflow**。
- **节目单**：每 30 分钟刷新一次（由 `update-epg.yml` 负责，整点后 1 分和 31 分运行）。因为广西移动官方接口只提供“当前正在播出”的节目，不提供全天节目表，所以只能高频抓取当前节目。
- 每次运行：抓取 → 生成 → 有变化才提交到仓库 → **把 `channels.m3u`、`epg.xml` 上传为 Releases 附件**（频道任务用新 tag 避免 CDN 缓存，节目任务更新现有附件）。
- 安全阈值：有效频道少于 20 个拒绝覆盖；节目抓取失败保留上一次的 `epg.xml`。
- 免费仓库连续 60 天没有任何提交，GitHub 会暂停定时任务；手动跑一次或改点东西就会恢复。

## 五、在播放器里用

- 播放列表 / 频道源、电子节目单（EPG / XMLTV）按第一节三条线路任选一条填写。
- 播放仍需在广西移动网络内（运营商内网 CDN 限制）。

电脑版工具同样支持订阅模式：设置里把频道 API、EPG 接口、写进 M3U 的 EPG 地址都改成第一节中的地址即可。

## 声明

本项目仅用于个人家庭学习研究，播放地址属于运营商内网资源，请勿商用或二次分发。
