# Dinh dang goi tin JSON

Request bat buoc co `request_id`, `type`, `data`. Response co `request_id`, `type`, `status`, `data`, `error`. `status` la `SUCCESS` hoac `ERROR`; loi gom `code` va `message`. Request sau dang nhap co them `session_token`.

```json
{"request_id":"uuid","type":"ECHO","data":{"message":"xin chao"}}
```

```json
{"request_id":"uuid","type":"ECHO_RESULT","status":"SUCCESS","data":{"message":"xin chao"},"error":null}
```
