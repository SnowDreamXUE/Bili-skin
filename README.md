# Bilibili 装扮/收藏集素材下载器

![GUI 界面预览](docs/gui-preview.png)

一个用于搜索并下载 Bilibili 装扮或收藏集素材的工具，支持 CLI 命令行版本和 GUI 图形界面版本。

## 功能特性

### GUI 版本 (v2.0.0)

- 🖥️ **图形界面**：柔和野兽派主题（零圆角、2px 深灰边、4px 硬阴影、粉彩强调、浅灰画布），统一几何描边图标；左侧搜索/皮肤列表，右侧封面墙、详情和下载队列；封面悬浮按 Vanilla-tilt 公式实现透视倾斜、旋转高光和静态柔和阴影；Windows 11 下使用原生背景模糊
- 🔍 **搜索功能**：搜索框位于左侧顶部，回车搜索装扮或收藏集
- 🖼️ **已下载优先**：未搜索时已下载皮肤置顶，并在右侧展示本地封面墙
- 📦 **资源选择**：点击皮肤后显示放大封面、详细信息和可下载资源；资源栏支持“全选/取消全选”；收藏集除卡片图片/视频/封面外，还支持评论背景、动态主题、动态表情包、头像挂件和权益素材；动态主题会下载原始主题包并自动解包，而不是只保存预览图和视频
- 🗑️ **本地管理**：已下载装扮/收藏集在左侧列表右键可删除本地目录，删除前会二次确认
- ⬇️ **下载管理**：左侧“添加所有到下载 (N)”显示待添加数量，“下载队列 (N)”随新增/删除实时更新；下载路径是带框按钮；“待下载”和“下载日志”各用一个简约面板，整行铺满，支持全部下载和选择下载两种模式
- 📊 **下载状态**：实时显示下载进度和状态（等待/下载中/已完成/失败）
- ⏸️ **暂停/继续**：支持暂停和继续下载任务
- 📁 **自定义路径**：默认下载到可执行文件所在目录，支持自定义路径；设置会本地保存，重启后自动加载

### CLI 版本 (v1.0.0)

- 🔍 **搜索功能**：支持通过关键词搜索装扮或收藏集
- 📦 **素材下载**：自动下载选中收藏集的所有图片资源
- 💾 **本地保存**：按收藏集名称创建文件夹，有序保存素材
- 🔄 **失败重试**：内置下载失败重试机制，提高下载成功率
- ⏱️ **指数退避**：智能延迟策略，避免频繁请求

## 使用方法

### GUI 版本

#### 方式一：直接运行可执行文件

1. 前往 [GitHub Releases](https://github.com/SnowDreamXUE/Bili-skin/releases) 页面下载最新版本的 `BiliGarbGUI.exe`
2. 将 `BiliGarbGUI.exe` 放到任意文件夹中
3. 双击运行即可（下载的文件会保存在 exe 所在目录）

#### 方式二：源码运行

```bash
cd gui_app
pip install -r requirements.txt
python main.py
```

#### 打包命令

推荐目录版：启动时不用解压，速度明显快于单文件版。

```bash
cd gui_app
pyinstaller gui_app_onedir.spec --distpath "dist-ui12" --workpath "build" -y
```

当前交付产物为 `dist-ui12/BiliGarbGUI/BiliGarbGUI.exe`，分发时要把整个 `BiliGarbGUI` 文件夹一起带上。若目标目录已存在且无法清理，换一个新的 `--distpath` 目录名即可。

如需单文件版（每次启动都要解压，较慢）：

```bash
cd gui_app
pyinstaller gui_app.spec --distpath "dist-single" --workpath "build"
```

### CLI 版本

#### 环境要求

- Python 3.6+
- `requests` 库

#### 安装依赖

```bash
pip install requests
```

#### 运行脚本

```bash
cd cli
python bilibili_garb_downloader.py
```

## 项目结构

```
.
├── cli/                            # CLI 版本
│   ├── bilibili_garb_downloader.py  # CLI 主程序
│   ├── bilibili_garb_downloader.spec # CLI 打包配置
│   ├── icon.ico                    # CLI 图标
│   └── version_info.txt            # CLI 版本信息
├── gui_app/                        # GUI 版本
│   ├── config/                     # 配置文件
│   │   ├── api.py                  # API 配置
│   │   └── style.py                # 样式配置
│   ├── core/                       # 核心模块
│   │   ├── api_client.py           # API 客户端
│   │   └── downloader.py           # 下载器
│   ├── ui/                         # UI 模块
│   │   ├── main_window.py          # 主窗口（只承载统一页面）
│   │   ├── library_page.py         # 统一素材库：列表 / 封面墙 / 详情 / 下载队列
│   │   ├── icons.py                # 统一几何描边 SVG 图标工厂
│   │   ├── style_utils.py          # 硬偏移阴影工具
│   │   ├── result_page.py          # 资源卡片组件（由统一页面复用）
│   │   ├── download_page.py        # 下载队列组件（嵌入统一页面）
│   │   └── threads.py              # 线程模块
│   ├── icon.ico                    # GUI 图标
│   ├── gui_app.spec                # GUI 打包配置
│   ├── main.py                     # GUI 入口文件
│   └── version_info.txt            # GUI 版本信息 (v2.0.0)
├── 装扮信息 API.md                 # 装扮相关 API 文档
├── 收藏集信息 API.md               # 收藏集相关 API 文档
├── 收藏集、装扮搜索 API.md         # 搜索相关 API 文档
└── README.md                       # 项目说明文档
```

## API 说明

本项目使用的 Bilibili API 接口文档详见项目中的 `.md` 文件：

- `装扮信息 API.md` - 装扮详情相关接口
- `收藏集信息 API.md` - 收藏集详情相关接口
- `收藏集、装扮搜索 API.md` - 搜索相关接口

## 注意事项

- 本工具仅供学习交流使用，请勿用于商业用途
- 下载的素材版权归 Bilibili 及原作者所有
- 请合理使用接口，避免频繁请求造成服务器压力

## 版本历史

### GUI v2.0.0

- 新增图形界面版本
- 支持资源类型选择下载，资源栏新增全选/取消全选
- 支持全部下载和选择下载模式
- 支持暂停/继续下载
- 默认下载路径为可执行文件所在目录
- 界面改为柔和野兽派视觉：零圆角、2px 深灰边、4px 硬阴影、粉彩强调

### CLI v1.0.0

- 初始版本
- 支持搜索和下载功能
- 支持失败重试机制

## 鸣谢

本项目 API 接口参考自以下开源项目，特此鸣谢：

- **[bilibili-API-collect](https://github.com/SocialSisterYi/bilibili-API-collect)** by SocialSisterYi

感谢作者对 Bilibili API 的整理和分享，为项目开发提供了重要参考。
