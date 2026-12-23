# 社团竞赛 —— 压测场景 + 造数 SQL 清单

> 覆盖 `社团竞赛Case_服务端结论_含结算_1130.xlsx` 里 33 条「服务端（需实跑）」+ 8 条「风险」，归并成 22 个可执行场景。
> **代码快照**：Server `ClubCompetition*.ts` 最后修改 2026-11-27，Settlement 2026-11-25。本清单按这两个版本写。
> 所有 SQL 都是 **SELECT / 定向 UPDATE 造数**，请在本地库执行；执行前先备份，或只对测试账号操作。

---

## 一、环境前提（4 项，任一不满足结论不可信）

| # | 检查 | 怎么查 | 期望 |
|---|---|---|---|
| 1 | **服务器时区** | `date; echo $TZ` | 必须 Asia/Shanghai。`getPhaseInternal` 用 `getDay()/getHours()`，UTC 会整体偏 8 小时 |
| 2 | **Redis/Tair 可用** | 看启动日志或 `redis-cli ping` | 排行、成员榜全依赖 `redisConn()`，没有它排名恒为空 |
| 3 | **时钟** | 本地可用 `ClockManager.useMockClock(offsetMs)` 模拟时间 | 跨期类用例必须靠它，不然要等到周二 |
| 4 | **结算触发** | Settlement 的 `clubCompetitionGroupingSettlement()` | 只在**周二 00:00~10:00** 执行，且会先结算上期。手工造 `settled_at` 更快 |

---

## 二、通用造数 SQL

把 `@PERIOD@` 换成本期开始时间（周二 10:00），`@CLUB@` / `@PLAYER@` 换测试值。

```sql
-- 0) 先把玩家塞进社团（无则插入）
INSERT INTO fan_club_member (club_id, player_id, status, join_at, role)
VALUES (@CLUB@, @PLAYER@, 'NORMAL', now(), 1)
ON CONFLICT DO NOTHING;

-- 1) 本期成员记录：占坑（参与抽签/领取宝箱的前提）
INSERT INTO club_competition_member
  (period_start_at, club_id, player_id, status, score, currency,
   completed_task_count, purchased_task_count, random_box_opened_count)
VALUES (@PERIOD@, @CLUB@, @PLAYER@, 'RESERVED', 0, 0, 0, 0, 0)
ON CONFLICT (period_start_at, club_id, player_id) DO UPDATE SET status = 'RESERVED';

-- 2) 让成员变成「已获分」（LOCKED，占坑不释放）
UPDATE club_competition_member
SET status='LOCKED', score=100, currency=100, completed_task_count=1, first_earned_at=now()
WHERE period_start_at=@PERIOD@ AND club_id=@CLUB@ AND player_id=@PLAYER@;

-- 3) 造一个可接任务的栏位
UPDATE club_competition_task
SET status='AVAILABLE', task_config_id=(SELECT (data->>'Id')::int FROM jsonb_array_elements('[]'::jsonb) data LIMIT 1),
    star=3, progress=0, progress_baseline=0, upgraded=false,
    assigned_player_id=NULL, refresh_ready_at=now()-interval '1 min'
WHERE period_start_at=@PERIOD@ AND club_id=@CLUB@ AND slot_index=1;
-- 注：task_config_id 直接从 config/matchtask.json 里挑一个真实 Id 填进去最省事

-- 4) 造「已完成待提交」的任务（校验进度门槛用）
UPDATE club_competition_task
SET status='CLAIMED', assigned_player_id=@PLAYER@, task_config_id=@TASKCFG@,
    star=3, progress=999999, progress_baseline=0,
    claimed_at=now(), deadline_at=now()+interval '30 min'
WHERE period_start_at=@PERIOD@ AND club_id=@CLUB@ AND slot_index=1;

-- 5) 抬社团总积分（开箱/兑换用；阈值 matchBoxNum=100）
UPDATE club_competition_period_record
SET total_score=1000, total_currency=1000
WHERE period_start_at=@PERIOD@ AND club_id=@CLUB@;

-- 6) 给玩家荣耀货币（兑换宝箱用，id=40）
UPDATE player_tokens SET num=100000
WHERE player_id=@PLAYER@ AND token_id=40;   -- 列名以实际表为准

-- 7) 造满员组（结算类用）：组容量 10、成员数 10
UPDATE club_competition_group
SET member_count=10, is_complete=true, settled_at=NULL
WHERE period_start_at=@PERIOD@ AND match_prototype_id=@MATCH@ AND group_no=1;

-- 8) 观测：并发后查有没有重复/超卖
SELECT club_id, obj_id, count(*) FROM club_competition_member
WHERE period_start_at=@PERIOD@ GROUP BY 1,2 HAVING count(*)>1;
SELECT player_id, score, currency, status, completed_task_count
FROM club_competition_member WHERE period_start_at=@PERIOD@ AND club_id=@CLUB@;
```

---

## 三、22 个场景

### A. 并发安全（最该压的一组）

| # | 场景 | 造数 | 操作 | 判定 | 关联用例 |
|---|---|---|---|---|---|
| A1 | 5 人抢同一栏位 | 栏位 AVAILABLE；5 个成员都 RESERVED | 5 个请求同时 `claimClubCompetitionTask(slot=1)` | 只 1 个 success，其余 810001/810002；`assigned_player_id` 只有 1 个值 | MG-0380/0148 |
| A2 | 同账号双设备接不同栏位 | 2 个栏位都 AVAILABLE | 同一 playerId 并发 claim slot1 / slot2 | 只成功 1 个，另一个 810002（唯一索引兜底） | MG-0381 |
| A3 | 同一任务重复提交 | 已 CLAIMED 且 progress 达标 | 同 player 连发 5 次 submit | 只有 1 次发奖；其余应返回业务码，**不能 500** | MG-0183/0384 |
| A4 | 10 人同时提交 | 10 个成员各持有已完成任务 | 10 并发 submit | 社团总积分 = 各次 points 之和；个人 score 各自正确；无重复 | MG-0284/0383 |
| A5 | 统一删除 vs 接取 | 栏位 AVAILABLE 且无进度 | 团长批量删 + 成员同时 claim | 只有一方生效；不能出现「任务已删但仍被持有」 | MG-0227/0382 |
| A6 | 购买次数并发 | purchasedTaskCount=0、钻石充足 | 同 player 连发 5 次 buy | 只扣 5 次钱、次数 +5；**不能丢更新** | MG-0213/0385 |
| A7 | 购买 + 特殊刷新同时 | 已 CLAIMED、钻石充足 | 同时 buy + refresh | 两笔扣费都成立、总额正确，余额不为负 | MG-0385 |
| A8 | 开箱并发（对照组） | availableCount≥2 | 同 player 并发 open×3 | 有行锁，最多扣到 0，不能超开 | MG-0260/0261 |

> **A3/A4/A6 是最可能出 500 的三个**：`submit` 和 `buy` 都没有 `pessimistic_write`，只靠 `__version`。
> 观测方法：抓服务端日志里的 `DATA_CONFLICT`，同时看 HTTP 是不是 500。业务上应该返回明确错误码。

### B. 跨期与时间窗

| # | 场景 | 造数 | 操作 | 判定 | 关联用例 |
|---|---|---|---|---|---|
| B1 | 22:00 整点提交 | mock 时钟设到 21:59:55 | 21:59:59 与 22:00:01 各提交一次 | 前者成功计入本期；后者 800001，积分不增加 | MG-0026/0199/0386 |
| B2 | 结算触发与清空 | 上一期 period_record + 未结算 group | 周二 09:59 / 10:00 各跑一次结算 | 09:59 执行、10:00 后跳过；新期 total_score=0，上期总分只进 previous_total_score | MG-0043/0032 |
| B3 | 结算重跑（幂等） | 已结算完的一期 | 手工把 `settled_at` 置 NULL 再跑一次 | **观察是否重复发称号邮件**（代码无幂等标记） | MG-0344 |
| B4 | 跨期栏位/次数重置 | 本期 refresh_count=8、purchased=3 | 跑下一期结算 | 新期 refresh_count=0、purchased_task_count=0、栏位数按 MatchNum 重新建 | MG-0044/0209 |
| B5 | 跨期成员记录清空 | 本期已有多条 operation_record | 跑下一期结算 | 新期查不到上期记录（按 period_start_at 隔离） | MG-0318 |

### C. Redis 排行

| # | 场景 | 造数 | 操作 | 判定 | 关联用例 |
|---|---|---|---|---|---|
| C1 | 初始排序 | 组内 5 个社团，total_score 都 0，等级/经验不同 | 跑结算初始化 | 顺序 = groupOrder→等级 DESC→经验 DESC | MG-0085/0086 |
| C2 | 提交后即时刷新 | 两社团分差 1 | 低分团提交一次 | 读榜立刻换位，不用重登 | MG-0282 |
| C3 | **0 分成员是否入榜** | 一个成员 currency=0，另一个 >0 | 查成员榜 | Redis 里 0 分被 zrem，但注释称读取侧回退补全 → **看最终接口返回有没有 0 分成员** | MG-0301/0312 |
| C4 | 退团后移出 | 成员 RESERVED 后 resume 退团 | 查成员榜 | RELEASED 被移除；LOCKED 保留 | MG-0302 |
| C5 | 跨组隔离 | 同赛制 2 个组各 3 个社团 | 分别读榜 | 只看到本组，不串组 | MG-0296/0297 |

### D. 红点与阶段展示（组合态）

| # | 场景 | 造数 | 操作 | 判定 | 关联用例 |
|---|---|---|---|---|---|
| D1 | 三类红点同时亮 | 任务可提交 + 可开箱 + 可兑换 | 调 `getClubCompetitionInfo` | taskRedDot / randomBoxRedDot / exchangeRedDot 三个都 true，聚合 redDot=true | MG-0347/0350/0353/0356 |
| D2 | 休赛期全部熄灭 | 同上数据，时钟设周二 08:00 | 同上 | randomBoxRedDot=false；任务红点=false | MG-0349/0352/0355 |
| D3 | 领奖期可开箱/可兑换 | 时钟设周一，可用次数≥1 | open + exchange | 都能成功（open 只拒 REST） | MG-0029/0246 |
| D4 | 兑换红点只亮最高档 | 荣耀=130，赛制当前档=2 | 查 boxInfo | 只有 CostBox≤130 的最高档 redDot=true | MG-0240/0242/0243 |

### E. 概率与权重

| # | 场景 | 造数 | 操作 | 判定 | 关联用例 |
|---|---|---|---|---|---|
| E1 | 星级分布 | 清空栏位 | 连续刷新 500 次，统计 star | 分布 ≈ MatchNewConfig.New 列（25/25/25/15/10） | MG-0127/0132/0133 |
| E2 | 宝箱奖励分布 | availableCount≥200 | 连续开箱 200 次 | 分布 ≈ MatchBoxConfig.Pro（合计 1000），大奖 Id=1 占比≈23% | MG-0275 |

---

## 四、并发脚本骨架（本机 PowerShell）

```powershell
$body = @{ netMessage = @{ playerId = '100001'; slotIndex = 1 } } | ConvertTo-Json -Depth 5
1..5 | ForEach-Object -Parallel {
    Invoke-RestMethod -Uri 'http://127.0.0.1:3000/claimClubCompetitionTask' `
        -Method Post -ContentType 'application/json' -Body $using:body
} -ThrottleLimit 5
```

并行数别超过 10，本地库连接池容易被压满，出现连接超时会被误判成业务 bug。

---

## 五、执行顺序建议

1. 先跑 **A 组 8 个并发**（最容易出货，且都是资损面）
2. 再跑 **B3 结算重跑**（称号重复发，一步就能验出来）
3. 然后 **C3 0 分成员**、**D 组红点**（纯读接口，成本低）
4. 最后 **E 组概率**（要跑量，放最后）
