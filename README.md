# 食阁记餐 · SC6117 Track 3 Demo

吃饭前拍一张，吃完再确认。第一次打开就能记餐，拍下的餐会先出现在待确认列表。饭后可以分别调整米饭、配菜或饮品实际吃了多少。想看每日热量和蛋白质目标时，再填写个人资料与运动习惯。训练改期后，相应日期的目标会一起更新。

[打开食阁记餐](https://sc6117-hawker-meal.streamlit.app/) · [保存可转发的手机二维码](https://raw.githubusercontent.com/russellpn520-gif/sc6117-hawker-meal-demo/main/assets/demo-qr.png)

## 两类数据来源

1. **每餐营养**来自 USDA、英国 CoFID、台湾食药署、FAO/INFOODS 西非食物表、新加坡官方与实测数据，以及注明市场的厂商菜单。共 19,115 条，按实际吃下的克数换算。[来源、数量与原表](data/SOURCES.md)
2. **一天需要多少。** Mifflin–St Jeor 成人静息能量消耗公式（1990）根据年龄、身高、体重和性别系数估算静息代谢。Demo 再结合活动量和训练日程设置每日热量目标。[公式原文](https://pubmed.ncbi.nlm.nih.gov/2305711/) · [项目计算代码](planning.py)

运动档位另参考 Cronometer 和 Polar，蛋白质与活动建议参考新加坡 HealthHub。各项依据和演示用的热量分配比例见下方「个人计划怎么算」。OpenAI GPT-5 mini 根据餐食、容器和可见参照物估计食物种类及份量范围。营养值由程序查表计算。

## 手机访问与协作

用 iPhone 相机扫码，或点上方「打开食阁记餐」。如 Safari 提示「此连接非私人连接」，先返回。核对网址和「设置 → 通用 → 日期与时间 → 自动设置」，再用蜂窝数据打开同一网址。若仍有警告，请将警告标题和域名发给维护者，截图时可遮住个人信息。[Apple 的连接安全说明](https://support.apple.com/zh-cn/102279) · [Apple 的网络排查步骤](https://support.apple.com/zh-cn/102456)

这个公共仓库可匿名浏览。组员登录 GitHub 后可点文件页右上角的铅笔，在个人副本中编辑，再通过 Pull Request 把改动提交给项目。直接推送至主分支需要仓库写权限。[编辑项目说明](https://github.com/russellpn520-gif/sc6117-hawker-meal-demo/edit/main/README.md) · [GitHub 网页编辑说明](https://docs.github.com/en/repositories/working-with-files/managing-files/editing-files)

## 启动

在本目录用 Python 3.12 和 uv 运行。

```sh
uv sync --locked --python 3.12
uv run streamlit run app.py --server.address 127.0.0.1 --server.port 8617
```

打开 [本地应用](http://127.0.0.1:8617)。菜名查表、营养换算、记餐和训练改期均可离线运行。单用户日志按新加坡日期存入本机 `.local/meals.sqlite3`，重新打开页面仍能看到当天记录。测试可通过 `TRACK3_DB` 指向独立的 SQLite 文件。

**照片识别**使用 OpenAI Responses API 和 `gpt-5-mini`。在手机上点「拍下这餐」或「从相册选」，浏览器会压缩照片并保存草稿。选好照片后会自动开始识别。服务端向 OpenAI 提交餐食照片和识别指令，关闭响应存储和自动重试。饭后再确认实际吃下的份量，才会计入日记。每餐识别详情显示 API 返回的实际输入、输出和合计 token 数。[模型说明与价格](https://developers.openai.com/api/docs/models/gpt-5-mini)

本机可在项目目录未跟踪的 `.env` 中设置 `OPENAI_API_KEY`，也支持环境变量。Windows 回环地址下另支持本机凭据管理器。查表、调整份量、确认记餐、训练改期及切换语言均消耗 0 个 API token。

## Streamlit Community Cloud

部署使用 `main` 分支、入口 `cloud_app.py` 和 Python 3.12。原二维码只含公开应用网址。每个浏览器通过本地随机标识找回自己的待确认餐、档案和日记。在共享手机上，同一浏览器的使用者也能打开这份日记。清除浏览器数据会失去原入口；浏览器限制本地存储时，按页面提示在当前会话完成确认。

待确认的实拍餐会在云端临时 SQLite 中保存压缩照片，并尝试在本机浏览器备份草稿。确认或舍弃后会移除草稿原图并更新设备备份。已确认的餐盘照片仅在该日记保留一张去除 EXIF 的 JPEG 缩略图，长边最多 320 像素、大小最多 25 KB，展开这餐即可查看。包装标签只保存确认后的数字。云端临时磁盘重置后，已备份的草稿可在原浏览器恢复。已确认日记、缩略图和个人档案依赖云端临时存储；在设置中清除日记会一并清除缩略图。

## 示例试玩与下一顿

点「试试示例鸡饭」，再点油饭旁的克数选「一半」。确认后打开「下一顿吃什么」即可看到附近的点单卡，展开卡片上方的筛选栏可以更换地标或用餐方式。选「就剩 1 顿」可看到符合偏好和预算的可选加配；勾选后主餐和加配一起进入草稿。顶部可点按或横拖切换拍照、日记和训练。同一行右侧的「米团」可以预览和确认训练改期，关闭后回到原页。试玩使用独立日记、预填的示例训练计划及本地图像，示例与快捷操作都在本地计算。退出试玩可回到自己的记录。

附近点单卡按地标或主动授权的大致位置计算直线距离，使用本地菜单资料与 NEA 清洗日期快照。打开 Google Maps 可以查路线、营业时间及食客评价。[食阁清单、菜单来源与清洗安排](data/HAWKER_SOURCES.md)

示例图由 Shoestring 摄于新加坡，作者已将原图置于公有领域，仓库版本经过 JPEG 压缩。餐盘参考份量可在记餐时修改。[照片出处](https://commons.wikimedia.org/wiki/File:Chicken_Rice_Singapore.JPG)

饮品按可调整的参考杯量计算。黑咖啡、红茶、无糖豆浆来自本地 USDA 条目。Kopi C Siu Dai 的示例杯按黑咖啡 175 g、淡奶 20 g、糖 5 g 分项查表；实际档口调配会有差异。[新加坡 HealthHub 点单用语](https://www.healthhub.sg/well-being-and-lifestyle/food-diet-and-nutrition/i-love-coffee-i-love-tea)

维护者在 **Settings → Secrets** 设置顶层 `OPENAI_API_KEY`。任何打开公开网址的访客都能直接使用餐食和包装标签识别，调用计入项目共享 API 额度。米团的自由提问使用单独的组内顾问码配置 `TEAM_COACH_CODE`（至少 12 位，兼容旧部署的 `TEAM_PHOTO_CODE`）。把更新推送至部署分支后，原网址和二维码会自动载入新版本。[Streamlit Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)

## 一分钟试用

页顶可随时切换「中文 / English」。语言偏好保存在当前浏览器，两种语言共用草稿、日记和训练计划。[English interface](https://sc6117-hawker-meal.streamlit.app/?lang=en)

**拍包装食品**时选「包装营养标签」，拍清营养成分表。对照原图上的每份、每包、每百克或每百毫升，输入实际吃掉的克数、毫升数或份数，点「按标签确认记餐」。可以补填读不清的数值。遇到接近四倍的能量单位差异时，应用会提示核对 kJ 与 kcal。照片识别和顾问都使用 GPT-5 mini。

**拍食阁或混合餐**时选「餐盘」。知道份重可以在选图前填入。若只匹配到配菜，页面会标出小计，可以补选整道主菜，另外点的配菜和饮品会保留。也可以逐项补齐，或明确保存为部分记录。当前日记里曾确认的同名菜会优先作为补选项；经常吃相同搭配时，点「再吃上次那餐」即可沿用上桌份量，再按这一餐的剩余情况确认。

1. **餐前**用 iPhone 扫原二维码，点「拍下这餐」。也可以从相册选一张餐食照，或按菜名查表。第一次使用就能拍照。
2. **餐后**用同一浏览器打开待确认的餐。点缩略图可放大，照片旁可重拍或删除草稿。清单和份量都对时，点「✓ 没问题，确认记餐」。误识别的菜可点行尾的 × 移除，也可撤销。咖啡、茶或无糖豆浆可在同一编辑入口按菜名搜索添加。
   如果剩下半碗饭，点米饭旁的克数选「一半」。混合餐可切到「按配料」分别调整。已确认的餐可在日记里展开，点「删除这餐」并再次确认，当天合计随即更新。
3. **记完餐**可以直接规划下一顿，或点「记下一餐」。建立个人计划后，首页显示能量、蛋白、碳水和脂肪，明细按需展开。有漏记时显示已记小计。在训练安排中调整日期时，可先看两天的热量目标，再决定是否确认改期。
4. **点「下一顿吃什么」**，按今天剩余顿数分配热量和三大营养素，再选「在外吃」或「自己做」，也可以只补个加餐。在外吃会看到一句可以对店员说的点餐搭配和参考份量，价格以店内菜单为准。自己做会看到一人份食谱、估算的食材成本和购物清单。可以直接浏览，再选填饮食偏好；过敏一栏留空会保留为「未填写」。同一本日记下次会沿用上次的用餐方式，也可以当场切换。点顶部右侧的「米团」可查看最近七天的记录、训练安排或追问。

快捷问题由程序直接读取这本日记，消耗 0 个 API token。自由提问需要组内顾问码。自由提问和真实照片识别都使用同一笔课程 API 额度。顾问用 LangChain 和 `gpt-5-mini` 的工具调用识别提问意图，只向模型发送当前问题、最近最多三条用户提问、工具说明和日期。应用从当前日记执行查询并生成回答，只有用户点确认才会保存改期。每次自由提问可展开查看实际用量。[顾问实现](coach.py)

在「训练安排 → ⚙ 课表设置」选可训练日、器械、时长和项目。系统从可用日中排课，按运动习惯将每周模板上限设为 2、3、5 或 6 天。经常运动者排四天混合训练时，课程包含推、拉、腿和一次自选有氧；改期也会检查相邻两周，给连续七天留出恢复日。改期保留原训练主题，原日与目的日同步重算目标。力量训练会显示具体动作、组数与目标次数。完成后可逐组记下实际次数和重量，也可标记漏练。下次建议会参考这些记录和恢复日。不填这些信息仍可继续使用原有四档计划。

### 个人计划怎么算

成人静息代谢使用 Mifflin–St Jeor 的静息能量消耗公式，单位为 kcal/天。年龄使用周岁，身高使用厘米，体重使用公斤。选择公式系数后显示一个估值；跳过就同时保留两种系数的上下界，以区间表示当天的热量参考量。未满 18 岁可单独使用记餐功能。[原始研究](https://pubmed.ncbi.nlm.nih.gov/2305711/)

| 近三个月的运动习惯 | 活动系数 | 初始每周建议 |
| --- | ---: | --- |
| 没有运动习惯，通常每周 0 天 | 1.20 | 从 1 次轻松步行开始 |
| 偶尔活动，通常每周 1–2 天 | 1.375 | 2 天活动 |
| 经常活动，通常每周至少 3 天 | 1.50 | 3 天活动，交替有氧和力量 |
| 专业运动员，系统备赛，通常每周训练超过 12 小时 | 1.90 | 6 个可改期的训练日，具体内容跟随教练安排 |

四档将主流应用的活动系数、训练频率和运动员训练量简化为一道选择题。初始日期从建档日算起并每七天重复。休息与训练的具体日期可以调整。[Cronometer 活动系数](https://support.cronometer.com/hc/en-us/articles/31974307318420-Energy-Expenditure) · [Polar 训练背景](https://support.polar.com/uk-en/support/what_is_my_training_background) · [新加坡身体活动指南](https://ch-api.healthhub.sg/api/public/content/05d4db1555854bd28def9106daf34a8d?v=5fc26500)

三种体态目标为减脂、增肌、减脂 + 增肌（默认）。按力量／有氧／休息日，演示系数分别为减脂 0.90／0.90／0.80、增肌 1.14／1.14／1.05、重塑 1.03／0.95／0.88。平时用全天静息代谢 × 活动系数；同步后用全天静息代谢 + 当天累计活动千卡。步数仅展示。当天数据覆盖更新，改期只改变对应日期的目标。运动员以及偏瘦且选择减脂或重塑的人使用维持系数。

每日蛋白参考量以 g/kg 参考体重计算。表中不同日型的小幅差值是本产品的规划设定。改期会把新日型带入两天的目标和下一餐建议。单独更新活动消耗会重算能量预算，以及相应的脂肪和碳水目标。运动营养的每日蛋白范围与运动后恢复依据见 [ISSN 立场声明](https://pubmed.ncbi.nlm.nih.gov/28642676/)。

| 体态目标 | 休息日 | 有氧日 | 力量或通用训练日 |
|---|---:|---:|---:|
| 减脂 | 1.8 | 1.9 | 2.0 |
| 增肌 | 1.6 | 1.7 | 1.8 |
| 减脂 + 增肌 | 1.9 | 2.0 | 2.1 |
| 减脂 + 增肌，久坐且无力量课表 | 1.4 | 1.5 | 1.6 |

BMI 超过 25 时，参考体重取 BMI 25 对应体重加超出部分的 40%。脂肪占 25%，重塑训练日 24%、休息日 30%，且不少于参考体重 × 0.7 g/kg（四舍五入）。区间目标按中点分配宏量营养素。非偏瘦减脂或重塑的能量下限为全天静息代谢与性别下限（1200 或 1500 kcal）的较高者。[Mifflin–St Jeor 公式](https://pubmed.ncbi.nlm.nih.gov/2305711/) · [NIH 运动营养资料](https://ods.od.nih.gov/factsheets/ExerciseandAthleticPerformance-HealthProfessional/)

在首页「同步健康数据」可复制 iPhone 快捷指令的 URL 模板。运行指令时只传当日活动千卡和可选步数。网页按新加坡日期写入打开链接的浏览器日记，并清除这两个查询参数。示例按钮使用虚构的 Apple Watch 数据，试玩日记与个人日记隔离。全天基础代谢是公式估算，活动能量只累计到同步时。[Apple 活动能量](https://developer.apple.com/documentation/healthkit/hkquantitytypeidentifier/activeenergyburned) · [设备能量估算验证](https://doi.org/10.3390/jpm7020003)

## 数据从哪里来

数据随应用发布，可离线按中英文检索寿司、墨西哥饭碗、鹰嘴豆泥、鹰嘴豆咖喱或西班牙海鲜饭等食物。相同菜名的不同做法保留各自出处。混合餐可按整道菜或识别出的配料记录，两种方式会替换对应项目。知道包装净重或实称克数时，可以在份量调整中校准。饭后独立选择每项实际吃下的比例，营养小计随各项实吃克数更新。[完整数据来源](data/SOURCES.md) · [MyFitnessPal 拍照记餐流程](https://support.myfitnesspal.com/hc/en-us/articles/360045761612-How-to-use-the-Meal-Scanner) · [Cronometer 拍照记餐流程](https://support.cronometer.com/hc/en-us/articles/39013533811092-Mobile-Photo-Logging)

## 数据结构与课堂、GitHub 参考

| 参考 | 在本项目里的取舍 |
| --- | --- |
| 本班 Session 2 的选课助手用 `ask_user` 暂停，请用户补足信息。见课堂教程包 `Session2_Tutorial(1).zip` 中的 `deepagent/app.py`。 | 记餐也有可见的确认步骤。照片模式通过 LangChain 获取结构化候选，用户核对种类和份量，Python 查表换算，然后写入日志。固定的记餐步骤用普通函数串联。 |
| 同课往届 **HirePrep** 用 `SavedInput` 表示输入，用 `SavedHistory` 关联当时的输入、输出、ID 和时间。[源码](https://github.com/chris-cc-eth/HirePrep/blob/3c2a08b12264ae9ee0fe4883164ef842a31f563b/lib/storage.ts) | 餐食草稿有稳定 ID；确认时将原始描述、建议份量、最终克数和营养快照一起存入 SQLite。可以复盘用户改了什么，重复提交同一草稿只写一笔。 |
| 同课往届 **Synapse** 把难例建模为 `HardSample`，保留原始内容和候选归属。[类型定义](https://github.com/CongxiangZhou/Synapse_AI-Powered-Knowledge-Base/blob/bcc3faeea8188879259108110f020a2c0e2f79af/types.ts) | 库外食物和模型疑点保留在 `input.unmatched`。后续可以筛出「漏酱料」「油饭与白饭混淆」等真实失败，回查输入。 |
| 课堂 Git 教程链接的 **tianhuat** 账号另有食品分类项目，以 `item_id` 关联图片、元数据和多个食物类别。[预测代码](https://github.com/tianhuat/food_image_classification/blob/ec600ab4ff24f5915b51521ae04eb97da091b508/food_prediction_test.py) | 参考它以标识符连接识别结果与食品条目的做法。该项目的标签描述食物类别，营养值由本项目自己的参考表提供。 |
| **Nutrition5k** 的餐盘记录包含食材 ID、每种食材的克数和全餐总量，同一餐盘的多次采样进同一个数据划分。[元数据与划分说明](https://github.com/google-research-datasets/Nutrition5k#dish-metadata) | `items[]` 按食物保存重量和营养。评测可按整餐拆分开发和测试样本，同一盘菜的多张图进同一组；新加坡食阁餐另行采集。 |
| **wger** 分开记实际次数和目标次数、实际重量和目标重量，单组记录关联训练场次和动作。[WorkoutLog](https://github.com/wger-project/wger/blob/aebe882a87c2236be896dde085b1d02b185999b9/wger/manager/models/log.py) | 每次力量训练保存动作、目标和实际完成的逐组次数、负重或漏练状态。训练日程保留独立的改期记录。 |

往届仓库用于比较设计。本届交付和评测要求见课程资料中的 `Capstone_Project_Spec_v2.pdf` 和 `Capstone_Project_Tracks_v2.pdf`。

### 已实现的字段

| 对象 | 主要字段及用途 |
| --- | --- |
| 食物参考项 | 稳定条目标识、原名和别名、营养基准重量、建议份重、四项营养值、来源代码和链接。 |
| 餐食草稿 | UUID、拍摄或选图时间、识别状态、压缩照片、建议条目、未匹配项、视觉份量范围。 |
| 已确认餐食 | 日期、确认时间、输入快照、各项盘中克数与实吃比例、`items[]`、`totals`。照片餐按拍摄或选图时的新加坡日期入账。每项保存 `food_id`、`confirmed_g`、参考营养、来源 URL 和折算值。 |
| 个人资料 | 昵称、年龄、身高、体重、活动档位、可选公式系数、目标、建档日期。 |
| 训练日期 | 每周模板加按日训练或休息的改动。改期在一个 SQLite 事务中完成，首页实时计算目标及余量。 |
| 力量训练记录 | 每次训练的日期、动作和逐组计划与完成值，用于下一次训练的进阶或减量。 |
| 饮食偏好 | 每人每餐预算、饮食方式、过敏原、回避食材与其他限制。不能核实某项限制时，先提示用户核对。 |

## 课程评测与验证范围

- **照片评测。** 两轮各 30 张照片，每张分别直接问模型及走 App 流程，公开逐张热量与三大营养素误差。最终版的 15 张包装背标均可计算，其中一张误读 kJ；15 张食阁照片中有 1 张自动完整、1 张只有小计、13 张需要人工补选。真实摊位逐盘称重、用户纠正后的误差仍待验证。[最终版同图评测](evaluation/release_report.md) · [首轮结果与失败案例](evaluation/paired_report.md) · [公开称重数据留出样本](evaluation/README.md)
- **训练与餐单。** 离线复核 3,048 个日程配置、144 个训练轨迹与 480 个餐单约束组合。扩展检查覆盖三种体态目标、力量与有氧分化、健康同步前后的热量与宏量营养，以及附近档口的过敏、清真、素食、菜单预算和清洗休业筛选。运行后可查看各类模拟用例的 JSON 计数。可执行性与易用性仍有待组员带着自己的日程和饮食偏好试用。[运行约束检查](evaluation/plan_constraints.py)

### Kopi C Siu Dai

本地参考配方按 200 g 一杯估算，用 175 g 黑咖啡、20 g 淡奶和 5 g 糖计算；档口的实际用量可能不同。The reference cup combines brewed coffee, evaporated milk and sugar. Each nutrient is scaled from the local USDA records. [Coffee](https://fdc.nal.usda.gov/food-details/2710375/nutrients) · [Evaporated milk](https://fdc.nal.usda.gov/food-details/2705399/nutrients) · [Sugar](https://fdc.nal.usda.gov/food-details/169655/nutrients)
