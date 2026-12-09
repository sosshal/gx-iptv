# 广西移动 IPTV · GitHub 自动更新（频道 + 节目单）

一个放在 GitHub 上的小项目：**每天自动抓频道表、每 10 分钟合并节目单，生成 `channels.m3u` 和 `epg.xml`，提交到仓库并发布到 Releases。**

以后你的播放器和电脑版工具都从 Releases 的固定地址取数据；节目单按频道择优 112114 > 电视猫（老张EPG） > 移动官方生成，不用开启 GitHub Pages。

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
| `generate.py` | 频道表生成脚本（核心，纯标准库） |
| `generate_epg.py` | 只刷新节目单的脚本 |
| `epg_merge.py` | 多源 EPG 解析与合并（112114 > 电视猫/老张EPG > 移动官方） |
| `.github/workflows/update.yml` | 每天更新频道表并发布 Releases |
| `.github/workflows/update-epg.yml` | 每 10 分钟刷新节目单 |
| `.gitignore` | 忽略临时文件 |
| `README.md` | 本说明 |
| `channels.m3u` | 自动生成的频道表（仓库副本） |
| `epg.xml` | 自动生成的节目单（仓库副本） |

## 三、数据来源与合并规则

**节目窗口：今明两天（今天 00:00 至后天 00:00，北京时间）。** 每次生成都覆盖当天和次日两天的排期，跨零点的节目保留真实起止时间；由 `epg_merge.py` 顶部的 `EPG_DAYS` 控制（改为 1 即只生成当天）。

- **频道表**：广西移动易视腾官方接口 `getChannels.shtml`（279 个有效频道，四类分组）。
- **第一优先**：112114 XMLTV（`https://epg.112114.xyz/pp.xml.gz`，失败时回退 `pp.xml` 与 GitHub 镜像）——有该频道当天节目就整频道采用。
- **第二兜底**：电视猫 / 老张 EPG 的 51zmt 镜像（`https://gitee.com/taksssss/tv/raw/main/epg/51zmte1.xml.gz`，github 镜像为备）——112114 没有该频道时才用。这也正是 `liliu.serv00.net/epg` 站点采用的电视猫数据源，每 2 小时同步一次；已核对央视节目与该站点逐条吻合（36/39 条开始时间与标题完全一致）。
- **最后兜底**：广西移动官方 `getNewPrograms.shtml` 的当前节目——以上两个外部源都没有该频道时才用。
- **可选追加**：如还有可公开访问的 XMLTV 源（如广西电信镜像），在仓库 Variables 中设置 `TELECOM_EPG_URL`（多个用逗号分隔）即可追加为更后一级兜底。

合并规则：**按天、按频道逐级择优，不做时段混合**。今明两天各自独立选源：当天先查 112114，有节目就用它；112114 次日没有的频道（它只提供当天数据）自动用电视猫补齐；两者都没有才用移动官方当前节目；全都没有则写一条当天占位。这样即使 112114 只有当天数据，第二天也能被电视猫填满，不会留空。

> 112114 并非覆盖全部频道；缺失频道（央视、凤凰、各卫视等）由电视猫补齐，两者都没有的（多为广西本地自办台、慢直播等）才退回移动官方当前节目。

### 频道排序规则

生成的 `channels.m3u` 按以下顺序排列（`#EXTGRP` 和 `group-title` 仍保持四大类）：

- **央视**：按频道号数字升序，`4K` / `8K` / 高清版跟同号频道排在一起；CGTN、中国国际电视台等无编号频道放最后。
- **卫视**：港台（凤凰等）→ 广西 → 广东（含深圳 / 珠江 / 南方）→ 其他省份按常用重要程度排序。
- **广西本地**：广西级频道在前，之后按地级市（南宁、柳州、桂林、北海……崇左）聚拢，同一地级市的频道排在一起。
- **特色频道**：按少儿卡通、教育、电影剧场、纪实纪录、体育竞技、综艺生活、购物、其他分类聚拢。

排序表写在 `generate.py` 的 `_SAT_PROV` / `_CITIES` / `_FEATURE_CATS` 常量里，想调整顺序直接改这几个表即可。

## 四、自动更新怎么工作的

- **频道表**：每天北京时间 08:00 更新一次（由 `update.yml` 负责），也可手动点 **Run workflow**。
- **节目单**：每 10 分钟刷新一次（由 `update-epg.yml` 负责，每小时第 1、11、21、31、41、51 分钟运行）。生成今明两天节目，按频道择优 112114 > 电视猫（老张EPG） > 移动官方当前节目，写入 `epg.xml`。
- 每次运行：抓取 → 合并 → 生成 → 有变化才提交到仓库 → **把 `channels.m3u`、`epg.xml` 上传为 Releases 附件**（频道任务用新 tag 避免 CDN 缓存，节目任务更新现有附件）。
- 安全阈值：有效频道少于 20 个拒绝覆盖；112114 或电视猫源抓取失败时仍输出移动官方当前节目，`epg.xml` 不会因此丢失。
- 免费仓库连续 60 天没有任何提交，GitHub 会暂停定时任务；手动跑一次或改点东西就会恢复。

## 五、在播放器里用

- 播放列表 / 频道源、电子节目单（EPG / XMLTV）按第一节三条线路任选一条填写。
- 播放仍需在广西移动网络内（运营商内网 CDN 限制）。

电脑版工具同样支持订阅模式：设置里把频道 API、EPG 接口、写进 M3U 的 EPG 地址都改成第一节中的地址即可。

## 声明

本项目仅用于个人家庭学习研究，播放地址属于运营商内网资源，请勿商用或二次分发。
