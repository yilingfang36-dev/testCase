# 记忆（test_case）

活动流程：`proposal/<活动>/<活动>需求拆解与待确认问题.md` + `case/<活动>Case.xlsx` + `_待确认清单.xlsx` + `_覆盖率自检.xlsx`。

## 规范
- `.xlsx`（openpyxl），主表 10 列：用例编号/主模块/模块/用例名称/用例描述/前置条件/操作步骤/预期结果/执行结果/备注。
- 编号 `<前缀>-<四位>` 连续唯一；用例名称全表唯一；主模块/模块合并单元格；表头加粗灰底居中换行+冻结首行；全表换行顶对齐；执行结果留空；备注前缀【待策划确认】/【需查库】/【并发】/【逆向】。
- 条数：单人 150~200，多人 300~400。策划未写明 → 按最合理预期写 + 挂【待策划确认】并登记清单。

## 交付（资料库）
- 只交付资料库 `case` 目录（`dir_id=EQWkpCuZAZcr`），TAPD 不上传；本地重生成三件套后直接覆盖（新建/删除/移动需先问）。
- 上传：`tdrive.file_upload`（覆盖加 `conflict_strategy="overwrite"`）→ PowerShell 内联 `curl.exe -X PUT -T <file> <url>` → `file_upload_complete`。`dir_list.size` 覆盖后不刷新，必须 `file_download` 比字节+校验。
- Market 三件套 file_id：`ENWdApxMwUUo`/`EAcFwwPJyeuS`/`EVMmfKGmbOxa`。

## 需求来源
- Wiki：`get_wiki`，`workspace_id=32013924`，`options.id` 传字符串；「数据结构/界面逻辑/美术需求」都读。
- docx：正文 + 界面逻辑表（第 2 列全是 VML 截图须导出看，`docx_parse.py`；批量拼联系表粗筛）。
- 无 Wiki 纯 TAPD 需求：先模糊搜确认无 Wiki；父需求→子需求（-技术/-美术/-测试，只有技术有正文）；图用 `get_image` 拿 URL 后 `curl.exe -s -L -o`。
- 截图只作示例，不作断言依据；设计表 xlsx 忽略前 3 行取枚举/权重/档位。

## 环境与工具
- Python：`C:\Users\abc\.workbuddy\binaries\python\envs\default\Scripts\python.exe`；Python 3.8（`D:\Python\Python3.8`）装了 playwright，托管 3.13 没有。
- bash 不可用 → 用 PowerShell；PowerShell 不回传 stdout，重定向文件再 Read。
- `.workbuddy/tools/`：`case_writer.py`、`gen_market.py`、`gen_match.py`(+`match_data/`)、`gen_courtesy.py`(+`courtesy_data/`)、`gen_layout.py`(+`layout_data/`)；用例按主模块切 `part_NN.py`，主脚本只管装载/编号/清单/自检。
- `write_case_workbook` 内 `dict(r)` 复制 rows（编号不回写）→ 调用前自编号并传 `number=False`。
- 自检表用 `{{N:主模块}}` 等占位符渲染；改大文件用一次性补丁脚本+锚点断言，改完 Read/Grep 复核。

## 客户端 UI 自动化
- 框架 `D:\WORK\screw\Client\testUI_ws\`（Cocos 3.8.6+FairyGUI）：`AutoTest.py --csv <名>`（CDP 连 Chrome 9222-9230，`localhost:7457`）+ `cases/*.csv` + `AutoTestLoader.ts` 的 `window.Cmd`。只改 `testUI_ws/` 与 `AutoTestLoader.ts`；新指令同步三处（`cmd_map.py` / `scheduler.py` / 规范文档，页面侧在 `AutoTestLoader.ts`）。
- **P3 通用指令（不绑模块）**：`net`（走 `MyClient.inst.request`，UI 列写 `/endpoint`，p1 写 `k=v;k=v`）、`state`（`points 5` 或内存路径）、`ui`（UI 名/路径/属性）、`if`（引用,比较符,右值,目标步）、`goto`（目标步）、`assertCond`（引用,比较符,右值，不成立判 ASSERT_FAIL 不重试）。引用：`state:points:5` / `state:Data.X.Y` / `ui:UI_x:m_a.m_b:prop`（支持 `getChildAt(0)`）/ `net:success` / `const:100`。`if/goto` 目标步 = 展开后 1-based 步号，上限 `MAX_JUMPS=500`；分支用例别用 `--resume`。
- 断言路径第一段可传子 UI 名（`UI_limit` + `UI_courtesy.m_...`）；`forceClick` 自动扫 attached subUI；`eval` 可访问 `Data`/`Cmd` 但 advisory（探针）。
- 已有：`layoutPlan_cases.csv`（37 步）、`courtesy_cases.csv`（42 步）、`courtesy_exchange_branch_cases.csv`（46 步，积分兑换不足/成功双分支示例）。
- 造数：统一 `net` 打 `/gMGiveReward`（`rewardType=3` points、`rewardId=5` 礼遇积分、`amount=200`；`playerId` 由鉴权中间件注入；服务端要求 `NODE_ENV=development`，否则返回 undefined 会 500）。**GM 只改服务端**，客户端内存要 `eval` 调 `Cmd.Data.CourtesyData.refreshInfo(false)` 才会更新（`/getCourtesyInfo` 回 `balances` → `receiveBalances`）。不确定某模块货币/积分能否 GM 发放 → 先问用户。
- 兑换链路：列表项 `m_btn_cost.m_state`（0 可买/1 不足）→ 点它开 `UI_pop_activityDetails`（`m_btn_get.m_isLack` 0/1）→ `maxNum<=0` 走 `Data.lackJump` 弹 `UI_pop_itemJump` 不发请求；服务端积分不足码 `830011`；商品配置 `remote/Config/courtesygoods.json`（Index1 金币 cost50…Index4 分钟卡 cost20）。
- 运行前置（新窗口自动跑用例，脚本 `.workbuddy/tmp/login_and_run.py`）：`start_accounts.py --accounts account1`（profile `C:\Temp\screw_accounts\account1`）→ GM 登录弹窗 `UI_pop_login`（`m_account.text='20261113'` → `m_btn_login.fireClick()`）→ `UI_login` 出现后 `m_btn_start.fireClick()`（"开始游戏"）→ 等 `UI_main` → 静等 ~15s → `UIMgr.CloseAllOtherUI('UI_main')` 清 `UI_pop_*` → 连续 3s 顶层只剩 `UI_main` → 跑 `AutoTest.py`。沙箱 PowerShell 起的 Chrome 命令结束即被清，必须单脚本串完。
- **列表项内子按钮**（如 `m_btn_cost`）用 `forceClick,<UI>,<列表名>.getChildAt(N).m_子按钮` 精确 `fireClick`；`clickListPath` 会点成整项（`Done (simulateClick on list item )`，onClick 不触发）。`assertCond` 是 runner 侧指令（页面侧只用 `Cmd.cond`），`Cmd` 查不到 `Cmd.assertCond` 属正常。`courtesy_exchange_branch_cases` 46/46 已于 2026-12-22 18:55 真机验证通过（`runs/2026_12_22_185509`）。
- 缺口：`net` 无白名单/写入保护；真机链路未跑 P3；`printListPath` 不支持子 UI 前缀（`courtesy.m_...` 报路径段解析失败）；`assertListCount` 走 `resolveListTarget` 支持。
- **CSV 两条硬规则**：① `eval` 只能写 `Cmd.Data`/`Cmd.UIMgr`/`Cmd.Enum_Function`（浏览器链路 page.evaluate 无裸 Data）；② `assertListItem` 的子组件断言写 `child:<名>` 放在 p3，p4 留空（写 `child:exists,m_xxx` 会拿 "exists" 当组件名→失败）。规范 460 行旧示例已修。
- `printListPath` 不支持子 UI 前缀（`courtesy.m_...` 报路径段解析失败）；`assertListCount` 走 `resolveListTarget` 支持。

## 结论与基准
- 规模：Market 496/22、社团竞赛 401/21（MG）、礼遇工坊 214/11（LY）、方案存档 171/9（FA，v4 首次进入自动生成方案一）。
- 派遣三支：未解锁→获得途径；已解锁无店→伙伴礼物弹窗；已解锁有店→直接派遣（顺序固定）。
- 积分两套数：进度按累计，兑换扣可用。收益「实时算+快照锁死」断言写换算关系不写固定值。
- 必测：收益加成来源/升级/归属；消耗型扣费时点/回滚/恢复；红点三层；多人竞速名额/跨期/共享池；多货币逐个 token id 对表；答复后跑「主体×时点×动作」矩阵。
- TAPD 项目 32013924 未启用任务类型；误建需求 `...375`/`...376` 待删；连接器 401 需面板重授权选企业身份。
