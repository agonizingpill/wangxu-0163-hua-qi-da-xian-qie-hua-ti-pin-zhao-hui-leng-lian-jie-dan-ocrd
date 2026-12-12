# 花期达 · 鲜切花替品召回与冷链截单接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 整扎批次

`POST /actions/offer`

请求字段为 lot (str)，farm (str)，cultivar (str)，shade (str)，styles (list)，bundles (int)，expiry (int)。首字段 `lot` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `invalid_yield`、`style_labels`、`lot_identity`、`lot_refill`、`shelf_extension`。

```json
{
  "lot": "L1",
  "farm": "西坡",
  "cultivar": "雪山",
  "shade": "白",
  "styles": [
    "婚礼"
  ],
  "bundles": 8,
  "expiry": 500
}
```

### 冷链装载窗

`POST /actions/loadplan`

请求字段为 van (str)，farm (str)，city (str)，cutoff (int)，arrival (int)，space (int)。首字段 `van` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `invalid_trip`、`unknown_farm`、`route_change`。

```json
{
  "van": "V",
  "farm": "西坡",
  "city": "昆明",
  "cutoff": 120,
  "arrival": 260,
  "space": 10
}
```

### 目的地禁售

`POST /actions/restrict`

请求字段为 notice (str)，farm (str)，city (str)，cultivar (str)，barred (bool)，reason (str)。首字段 `notice` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `unknown_product`、`notice_scope`、`missing_embargo`。

```json
{
  "notice": "N",
  "farm": "西坡",
  "city": "昆明",
  "cultivar": "雪山",
  "barred": true,
  "reason": "产地复核"
}
```

### 替花融合召回

`POST /actions/source`

请求字段为 request_id (str)，city (str)，cultivar (str)，shade (str)，style (str)，need (int)，minute (int)，deadline (int)。首字段 `request_id` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注lots、plans。

常见拒绝代码包括 `invalid_order`、`already_dispatched`、`retroactive_search`。

```json
{
  "request_id": "Q",
  "city": "昆明",
  "cultivar": "雪山",
  "shade": "白",
  "style": "婚礼",
  "need": 5,
  "minute": 80,
  "deadline": 300
}
```

### 出库截单

`POST /actions/dispatch`

请求字段为 ticket (str)，request_id (str)，lot (str)，minute (int)。首字段 `ticket` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注loaded。

常见拒绝代码包括 `outside_offer`、`already_dispatched`、`sale_hold`、`supply_changed`、`truck_closed`。

```json
{
  "ticket": "D",
  "request_id": "Q",
  "lot": "L2",
  "minute": 95
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
