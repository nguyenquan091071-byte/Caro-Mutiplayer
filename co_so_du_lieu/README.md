# Co so du lieu Caro Multiplayer

File `caro_schema_mysql.sql` la file SQL duy nhat cua du an, tao 23 bang, 4 view va 2 trigger.

```powershell
mysql -u root -p < co_so_du_lieu/caro_schema_mysql.sql
```

Khong dung `DROP DATABASE`. DDL nay la ban dong bo theo `Caro_ERD.html` va `Bao_cao_Caro.docx`, gom dung cac bang `nguoi_choi`, `phong_choi`, `giai_dau_*`, `lich_su_*` va cac bang su kien trong ERD. Neu database da chay schema cu voi ten bang khac, can backup va viet migration rieng; khong chay chen de tranh tao hai bo bang lech nhau.
