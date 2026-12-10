# Plugin_BaseShowcaseMap — 特效演示关卡模板（UE 5.8）

> 一个**纯编辑器**插件：装好后 `文件 > 新建关卡` 的模板列表里会多出第五个模板
> **「特效演示关卡」**，点一下就能得到一个已经调好光、雾、后期和地形的演示场景。
>
> An editor-only UE 5.8 plugin that adds a fifth entry (特效演示关卡) to **File → New Level**.

本仓库包含插件的**源码与内容**。两个可执行交付物在
[Releases](https://github.com/Fantome2me/UE_Plugin_BaseShowcaseMap/releases)：

| 资源 | 内容 |
|---|---|
| `Plugin_BaseShowcaseMap.zip` | 编好的插件（含 `Binaries/Win64` 的 DLL 与全部内容），拖进 `Plugins/` 即可用 |
| `UE_BaseShowcaseMap_Project.zip` | 宿主 UE 工程（`.uproject` + Config + Source + 已内置本插件），解压后用 UE 5.8 打开就进演示关卡 |

---

## 1. 安装

1. 把 `Plugin_BaseShowcaseMap` 整个文件夹放进 `<你的工程>/Plugins/`；
2. 打开工程，`编辑 > 插件` 里启用（`EnabledByDefault=false`，默认不自动启用）；
3. 重启编辑器；
4. `文件 > 新建关卡` → 模板列表第五项 **特效演示关卡**。

想直接看效果就下 `UE_BaseShowcaseMap_Project.zip`：它的 `GameDefaultMap` 与 `EditorStartupMap`
都指向本插件的模板关卡，打开工程即进入演示场景。

环境要求：**Unreal Engine 5.8**、Windows、DX12（SM6）。工程开了 Lumen / 光线追踪 / Substrate，
没有这些能力的机器画面会明显不同。

---

## 2. 插件做了什么

`Source/Plugin_BaseShowcaseMap/Private/Plugin_BaseShowcaseMap.cpp`，一个 Editor 模块，
`LoadingPhase = PostEngineInit`，只做一件事：

```
FNewLevelDialogModule::CreateAndShowNewLevelDialog()
    -> GUnrealEd->GetTemplateMapInfos()          // 默认四条模板
    -> 本模块绑定 OnGetTemplateMapInfos()，
       返回「默认四条 + 特效演示关卡」
```

注册的模板项：

| 字段 | 值 |
|---|---|
| Map | `/Plugin_BaseShowcaseMap/Map_Showcase/Map_Showcase` |
| Thumbnail | `/Plugin_BaseShowcaseMap/UI/T_TemplateThumbnail` |
| DisplayName | `特效演示关卡` |
| Category | `Showcase` |

> 刻意**没有**用 `项目设置 > 编辑器 > EditorTemplateMapOverrides`：`UUnrealEdEngine::RebuildTemplateMapData()`
> 里只要那个数组非空就会 `TemplateMapInfoCache.Reset()`，结果是**替换**原有四条而不是追加。

---

## 3. 默认关卡 `Map_Showcase` 的各项参数

以下数值不是从脚本里抄的，是**直接从关卡资产里读出来的**（`Scripts/dump_showcase_params*.py`
用 UE 5.8 的 Python API 遍历关卡与后处理结构体后导出）。

### 3.1 关卡构成

一共 5 个 Actor，没有任何静态网格体、蓝图或粒子：

| Actor | 位置 (cm) | 旋转 (Pitch, Yaw, Roll) | 缩放 |
|---|---|---|---|
| DirectionalLight | (730, −240, 40) | (−20, 180, 174) | 2.5 |
| SkyLight | (670, −460, 0) | (0, 0, 0) | 1 |
| ExponentialHeightFog | (1160, 30, 40) | (0, 0, 0) | 1 |
| Landscape | (−409500, −409500, 0) | (0, 0, 0) | **100** |
| PostProcessVolume | (1160, 50, 170) | (0, 0, 0) | 1 |

World Settings：`KillZ = −1048575`、`World to Meters = 100`、`Enable World Bounds Checks = true`、
GameMode 未指定。

### 3.2 DirectionalLight（冷色低角度主光）

| 参数 | 值 |
|---|---|
| Intensity | **2.0** lux |
| Light Color | **(158, 194, 255)** → (0.620, 0.761, 1.000) |
| Use Temperature | false（Temperature 6500，未启用） |
| Mobility | Stationary |
| Cast Shadows | true |
| Indirect Lighting Intensity | 1.0 |
| Specular Scale | 1.0 |
| Atmosphere Sun Light | **false**（不参与大气，天空由雾自己造） |

### 3.3 SkyLight（引擎内置 cubemap，低强度）

| 参数 | 值 |
|---|---|
| Intensity | **0.20** |
| Light Color | **(102, 140, 230)** → (0.400, 0.549, 0.902) |
| Source Type | **Specified Cubemap** |
| Cubemap | `/Engine/EngineMaterials/DefaultCubemap` |
| Real Time Capture | **false** |
| Lower Hemisphere is Black | false |
| Lower Hemisphere Color | **(0.015, 0.020, 0.035)** |
| Mobility / Affects World | Stationary / true |

### 3.4 ExponentialHeightFog（近黑的天空 + 地平线光带）

| 参数 | 值 |
|---|---|
| Fog Density | **1.5e-4** |
| Fog Height Falloff | **0.0085** |
| Fog Inscattering Luminance | **(0.06, 0.08, 0.12)** |
| Directional Inscattering Luminance | **(0.5, 0.7, 1.0)** |
| Directional Inscattering Exponent | **1.5** |
| Directional Inscattering Start Distance | 0 |
| Start Distance | 0 |
| Fog Max Opacity | 1.0 |
| Volumetric Fog | **false** |

> 雾密度单位是 `exp2(−Density × 距离cm)`，所以公里级场景的合理值在 `1e-4 ~ 1e-6`，不是 `0.02`。

### 3.5 Landscape（16900 个组件，这就是关卡 189 MB 的原因）

| 参数 | 值 |
|---|---|
| Scale | **(100, 100, 100)** |
| Landscape Components | **16900** 个 |
| Material Slot 0 | **`/Engine/EngineMaterials/WorldGridMaterial`** |
| Landscape Material（Actor 属性）| 空，材质是逐组件设的 |
| Hole Material | 空 |
| Mobility | Static |

地面看起来是灰蓝格子，原因就是引擎自带的 **WorldGridMaterial**，不是自制的棋盘材质。

### 3.6 PostProcessVolume

`Enabled = true`、`Unbound = true`、`Priority = 0`、`Blend Radius = 100`。
Blendables：**1 个 —— `M_PP_ChromaticAberration`**。

**只 override 了下面这些**（其余都是引擎默认值，也在表里标出实际生效值）：

| 组 | 参数 | 值 |
|---|---|---|
| 曝光 | Exposure Offset | **3.0** |
| 曝光 | Auto Exposure Bias | **3.0** |
| 曝光 | Eye Adaptation Min / Max Brightness | **2.0 / 2.0**（两者相等 = 固定曝光，不做自适应） |
| 曝光 | Auto Exposure Method | Histogram |
| 全局光照 | Dynamic Global Illumination Method | **Lumen** |
| 调色 | Color Contrast | **(0.9, 0.9, 0.9, 1)** |
| 调色 | Color Gain | **(1.1, 1.1, 1.1, 1)** |
| 白平衡 | White Temp | **6600** |
| 暗角 | Vignette Intensity | **0.78** |
| 暗角 | Vignette Color | **(0, 0, 0.1)**（偏蓝） |
| 暗角 | Vignette Center | (0.5, 0.5) |
| 镜头 | Motion Blur Amount | **0.15** |
| 镜头 | Scene Fringe Intensity | **0.0**（引擎自带色散关掉，色散由后期材质自己做） |
| 环境 | Ambient Cubemap Intensity / Tint | **1.2** / (1, 1, 1)（Cubemap 本身为空） |

未 override、但仍在生效的引擎默认值（换工程时会变，这里记录本关卡的实际观感来源）：

| 参数 | 生效值 |
|---|---|
| Bloom Intensity | 0.675（各层 Size 0.3 / 1 / 2 / 10 / 30 / 64，Method = SOG） |
| Film Slope / Toe / Shoulder / White Clip | 0.88 / 0.55 / 0.26 / 0.04 |
| Blue Correction | 0.6 |
| Expand Gamut | 1.0 |
| Tone Curve Amount | 1.0 |
| Tonemapping Method | Filmic |
| Color Saturation / Gamma / Offset | 中性 (1,1,1,1) / (1,1,1,1) / (0,0,0,0) |
| Local Exposure | Bilateral，Highlight / Shadow Contrast Scale 各 0.8（工程级） |
| Lumen | Final Gather / Reflections quality 各 1.0，Screen Traces on，Max Trace Distance 20000 |
| Depth of Field | 引擎默认启用，f/4 |

### 3.7 后期材质 `M_PP_ChromaticAberration`

| 项 | 值 |
|---|---|
| 用途 | PPV 的 Blendable，替换引擎自带的 Scene Fringe 做色散 |
| 通道缩放 | **CAScaleR = 0.018522**、**CAScaleG = 0.0106848** |
| 推导 | `0.007 × (611.3 − 464.3) = 1.0290`、`0.007 × (549.1 − 464.3) = 0.5936`，再乘 0.018 得上面两个值 |
| 公式 | `uvC = (0.5 − mask × 0.5 × CAS) × p + 0.5`，与引擎 `PostProcessTonemap.usf` 的 `CAUV = LensUV − LensUV × CAScale`（`StartOffset = 0`）对齐 |
| 遮罩贴图 | `T_CA_Mask`（`Content/Map_Showcase/PP/T_CA_Mask.uasset`） |
| 参数 | **无**标量/向量/贴图参数，全部烘成常量节点 |

### 3.8 地面材质 `M_Showcase` 与贴图

| 资产 | 说明 |
|---|---|
| `M_Showcase` | Opaque / Default Lit / 单面，**无任何参数**（常量节点） |
| `T_Checkerboard` | 1024 棋盘格 |
| `T_CheckerBlackGrey` | 黑灰棋盘格 |
| `Mat_Land/Inst_Showcase` | 材质实例，**当前没有被关卡引用**（地面用的是 WorldGridMaterial），且无参数 |
| `Map_Showcase/Inst_Showcase` | **ObjectRedirector**，是从 `/Game/Map_Showcase` 迁进插件时留下的重定向器 |
| `UI/T_TemplateThumbnail` | 「新建关卡」列表里显示的缩略图 |

### 3.9 工程级渲染设置（`Config/DefaultEngine.ini`）

```ini
[/Script/EngineSettings.GameMapsSettings]
GameDefaultMap=/Plugin_BaseShowcaseMap/Map_Showcase/Map_Showcase
EditorStartupMap=/Plugin_BaseShowcaseMap/Map_Showcase/Map_Showcase

[/Script/Engine.RendererSettings]
r.AllowStaticLighting=False
r.Shadow.Virtual.Enable=1
r.GenerateMeshDistanceFields=True
r.DynamicGlobalIlluminationMethod=1     ; Lumen
r.ReflectionMethod=1                   ; Lumen
r.SkinCache.CompileShaders=True
r.RayTracing=True
r.RayTracing.RayTracingProxies.ProjectEnabled=True
r.Substrate=True
r.Substrate.ProjectGBufferFormat=0
r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange=True
r.DefaultFeature.LocalExposure.HighlightContrastScale=0.8
r.DefaultFeature.LocalExposure.ShadowContrastScale=0.8
```

Windows 目标：`DefaultGraphicsRHI=DX12`、`PCD3D_SM6`；硬件等级 Desktop / Maximum。

---

## 4. 仓库内容

```
Plugin_BaseShowcaseMap.uplugin
Source/Plugin_BaseShowcaseMap/
    Plugin_BaseShowcaseMap.Build.cs          Core, CoreUObject, Engine
    Private/Plugin_BaseShowcaseMap.cpp       UnrealEd, Projects, Slate, SlateCore
Content/
    Map_Showcase/Map_Showcase.umap           ⚠ 不在仓库里，见下方说明（189 MB）
    Map_Showcase/Inst_Showcase.uasset        历史遗留的 ObjectRedirector
    Map_Showcase/Mat_Land/                   M_Showcase + 两张棋盘贴图 + 未引用的实例
    Map_Showcase/PP/                         M_PP_ChromaticAberration + T_CA_Mask
    UI/T_TemplateThumbnail.uasset            新建关卡缩略图
Scripts/                                     当时用来搭这个关卡的 Python（见第 5 节）
```

> **关卡文件 `Map_Showcase.umap` 不在仓库里。** 它 189 MB（16900 个 Landscape 组件），
> 超过 GitHub 单文件 100 MB 的硬上限；Git LFS 也能用，但在这条线路上 189 MB 的上传速度是
> 几十 KB/s（要一个多小时，且历史上大文件上传经常被连接重置），不划算。
>
> 所以：**仓库给你源码 + 除关卡之外的全部内容；要用插件请下 Release：**
> `Plugin_BaseShowcaseMap.zip`（插件本体，含关卡）或 `UE_BaseShowcaseMap_Project.zip`（含插件与关卡的完整工程）。
> 想自己把关卡也放进仓库，`git lfs track "*.umap"` 之后按需提交即可。

---

## 5. 关于 `Scripts/` 与这些数值的来源

`Scripts/` 里是搭这个关卡时用的 Python（`setup_showcase_look.py`、
`create_pp_chromatic_aberration.py`、`make_landscape_checker_material.py`、
`wire_ca_to_ppv2.py` 等），可以当复现脚本读。

**但脚本里的常量不等于关卡实际的值。** 关卡后来被手动调过，例如：

| 参数 | 脚本里的值 | 关卡实际值 |
|---|---|---|
| DirectionalLight 旋转 | pitch −8 / −6，yaw 200，roll 0 | **(−20, 180, 174)** |
| SkyLight Intensity | 0.30 / 0.35 | **0.20** |
| SkyLight Color | (0.40, 0.55, 0.90) | **(102, 140, 230)** |
| Fog Density | 0.030 / 1e-5 | **1.5e-4** |
| Fog Height Falloff | 0.10 / 0.05 | **0.0085** |
| Directional Inscattering | (0.030, 0.045, 0.070)，start 300 | **(0.5, 0.7, 1.0)**，start 0，exponent 1.5 |

所以第 3 节的表是**唯一权威**的来源：它是用 `Scripts/dump_showcase_params.py` 与
`Scripts/dump_showcase_params2.py` 在 UE 5.8 里直接读关卡资产导出的。改完关卡后重跑这两个
脚本，就能拿到新的参数表。

---

## 6. 已知的小瑕疵

- `Map_Showcase/Inst_Showcase` 是 ObjectRedirector，可以安全删除（先确认没有蓝图引用）。
- `Mat_Land/Inst_Showcase` 没有被任何 Actor 引用。
- `Landscape` 的 `LandscapeMaterial` 属性为空，材质设在组件上——在细节面板里改地面材质要选中组件。
- 关卡 189 MB 全部来自 16900 个 Landscape 组件，和光照无关。

---

## 7. 许可

本仓库暂无 LICENSE 文件；在作者补充之前，默认保留所有权利。

`/Engine/EngineMaterials/DefaultCubemap` 与 `/Engine/EngineMaterials/WorldGridMaterial`
是 Unreal Engine 自带资产，不随本仓库分发。
