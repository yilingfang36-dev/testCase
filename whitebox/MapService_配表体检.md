# MapService 配表体检结果

数据源：`D:\WORK\screw\Server\src\map\mapData.json` + `config\street*.json` + `config\taskgroup.json`

```
=== 数据量 ===
mapData 条目: 409
streetzone: 20 | streetwasteland: 69 | streetfunction: 17 | streetfacilities: 30 | streetshop: 10 | taskgroup: 299

=== mapData class 分布 ===
  wasteland    359
  facilities   21
  function     17
  shop         7
  mark         5

=== mapData typ 分布 ===
  typ=0      359
  typ=2      21
  typ=5      17
  typ=1      7
  typ=None   5

=== [1] objId 重复 ===
  重复 objId 数量: 0 []

=== [2] mapData(class=wasteland) -> streetwasteland 缺配 ===
  缺配 id (0): []

=== [3] mapData(class=function) -> streetfunction 缺配 ===
  缺配 id (0): []

=== [4] mapData.region -> streetzone 缺配 ===
  region 非整数类型的条目: 11 [(1084, '', 'str'), (1131, '', 'str'), (615, '', 'str'), (616, '', 'str'), (1117, '', 'str'), (1085, '', 'str'), (1097, '', 'str'), (1098, '', 'str'), (1099, '', 'str'), (1100, '', 'str')]
  mapData 区域: ['', '1', '10', '11', '12', '13', '14', '15', '16', '17', '18', '19', '2', '20', '3', '4', '5', '6', '7', '8', '9']
  streetzone 区域: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]
  缺 streetzone 的区域: ['']

=== [5] streetwasteland Width/Height 异常(<=0 或缺失) ===
  异常条数: 0 []

=== [6] streetzone 数值异常 ===
  Level<0: []
  Price<=0: []
  RewardNum<=0: []
  RewardId<=0: []

=== [7] streetfunction.TaskGroup 校验 ===
  配了 TaskGroup>0 的功能建筑: 17 个
  TaskGroup 在 taskgroup 表里找不到的: 0 []
  TaskGroup=0 的功能建筑(直接可解锁): 0 个 -> []
  Cost<=0: [(1, 0), (8, 0), (9, 0), (10, 0), (11, 0), (12, 0), (13, 0)]
  IsBreak 缺失/非布尔: []

=== [8] taskgroup 组内 Index 重复 / Pro<=0 ===
  组内 Index 重复的组: 0 []
  Pro<=0 的条目: []
  组内条目数分布: Counter({1: 75, 3: 74, 2: 1})

=== [9] 反向：表里有条目但 mapData 没引用 ===
  streetwasteland 未被引用: 53 个
  streetfunction 未被 mapData 引用: 0 个 -> []

=== [10] shop/facilities 结构（迁移用） ===
  streetshop 字段: ['Area', 'Door', 'Height', 'Id', 'Name', 'Skin', 'Tag', 'UnlockLevel', 'Width']
  streetfacilities 字段: ['Height', 'Id', 'Name', 'PriceRatio', 'ShopId', 'Skin', 'Task', 'Width']
  streetshop.Area 格式非 'w,h': []

```
