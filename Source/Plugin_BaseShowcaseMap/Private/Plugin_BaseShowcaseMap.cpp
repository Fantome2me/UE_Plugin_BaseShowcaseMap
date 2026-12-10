// Plugin_BaseShowcaseMap - 给「文件 > 新建关卡」对话框注入第五个模板。
//
// 机制（已对照 UE 5.8 源码核实）：
//   FNewLevelDialogModule::CreateAndShowNewLevelDialog()
//       -> GUnrealEd->GetTemplateMapInfos()
//          -> GetTemplateMapInfosDelegate.IsBound()
//               ? GetTemplateMapInfosDelegate.Execute()
//               : GetProjectDefaultMapTemplates()   // 即 TemplateMapInfoCache，内含原有四个
//
// 注意：不要用 Project Settings 的 EditorTemplateMapOverrides ——
//   UUnrealEdEngine::RebuildTemplateMapData() 里只要该数组非空就会
//   TemplateMapInfoCache.Reset()，会**替换掉**原有四个而不是追加。
//
// 本模块的做法：绑定 OnGetTemplateMapInfos() 委托，返回「默认列表 + 本插件模板」。

#include "CoreMinimal.h"
#include "Modules/ModuleManager.h"
#include "Misc/Paths.h"

#if WITH_EDITOR
#include "Editor.h"
#include "UnrealEdGlobals.h"
#include "Editor/UnrealEdEngine.h"
#include "Editor/TemplateMapInfo.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogBaseShowcaseMap, Log, All);

namespace
{
	/** 模板资源路径：内容由本插件提供（挂载点为 /Plugin_BaseShowcaseMap） */
	const TCHAR* GTemplateMapPath      = TEXT("/Plugin_BaseShowcaseMap/Map_Showcase/Map_Showcase.Map_Showcase");
	const TCHAR* GTemplateThumbnailPath = TEXT("/Plugin_BaseShowcaseMap/UI/T_TemplateThumbnail.T_TemplateThumbnail");

	/** 显示名（中文直接写，源码以 UTF-8 保存） */
	const TCHAR* GTemplateDisplayName  = TEXT("特效演示关卡");

	/** 委托返回用的静态数组（必须活到会话结束） */
	TArray<FTemplateMapInfo> GCombinedTemplates;
}

class FPlugin_BaseShowcaseMapModule : public IModuleInterface
{
public:
	virtual void StartupModule() override
	{
#if WITH_EDITOR
		if (!GUnrealEd)
		{
			UE_LOG(LogBaseShowcaseMap, Warning, TEXT("GUnrealEd 为空，跳过模板注册"));
			return;
		}

		GUnrealEd->OnGetTemplateMapInfos().BindRaw(this, &FPlugin_BaseShowcaseMapModule::HandleGetTemplateMapInfos);
		UE_LOG(LogBaseShowcaseMap, Log, TEXT("已注册「新建关卡」模板：%s"), GTemplateDisplayName);
#endif
	}

	virtual void ShutdownModule() override
	{
#if WITH_EDITOR
		if (GUnrealEd)
		{
			GUnrealEd->OnGetTemplateMapInfos().Unbind();
		}
		GCombinedTemplates.Reset();
#endif
	}

private:
#if WITH_EDITOR
	const TArray<FTemplateMapInfo>& HandleGetTemplateMapInfos() const
	{
		// 先取引擎/项目的默认四个（直接读缓存，不会递归进委托）
		GCombinedTemplates = GUnrealEd->GetProjectDefaultMapTemplates();

		// 避免重复注册
		auto AlreadyAdded = [this]()
		{
			const FString Want = FString(GTemplateMapPath);
			for (const FTemplateMapInfo& Info : GCombinedTemplates)
			{
				if (Info.Map.ToString().Equals(Want, ESearchCase::IgnoreCase))
				{
					return true;
				}
			}
			return false;
		};

		if (!AlreadyAdded())
		{
			FTemplateMapInfo Info;
			Info.Map = FSoftObjectPath(GTemplateMapPath);
			Info.Thumbnail = FSoftObjectPath(GTemplateThumbnailPath);
			Info.DisplayName = FText::FromString(FString(GTemplateDisplayName));
			Info.Category = TEXT("Showcase");
			GCombinedTemplates.Add(MoveTemp(Info));
		}

		return GCombinedTemplates;
	}
#endif
};

IMPLEMENT_MODULE(FPlugin_BaseShowcaseMapModule, Plugin_BaseShowcaseMap)
