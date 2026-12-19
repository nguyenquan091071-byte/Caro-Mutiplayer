-- Caro Multiplayer - DDL chuan theo Caro_ERD va Bao_cao_Caro
-- 24 bang, 4 view, 2 trigger. Khong dung DROP DATABASE.
CREATE DATABASE IF NOT EXISTS caro_multiplayer CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE caro_multiplayer;

CREATE TABLE IF NOT EXISTS bac_rank (
  bac CHAR(1) PRIMARY KEY, diem_toi_thieu INT NOT NULL, diem_thang INT NOT NULL, diem_thua INT NOT NULL
) ENGINE=InnoDB COMMENT='Bac xep hang E den A';
CREATE TABLE IF NOT EXISTS cap_do (
  cap_do TINYINT PRIMARY KEY, xp_toi_thieu INT NOT NULL UNIQUE, mo_khoa_dau_giai TINYINT(1) NOT NULL DEFAULT 0
) ENGINE=InnoDB COMMENT='Cap do 1 den 10';
CREATE TABLE IF NOT EXISTS cau_hinh_thuong_giai (
  bac CHAR(1) PRIMARY KEY, diem_moi_tran_thang INT NOT NULL, diem_ban_ket INT NOT NULL, diem_a_quan INT NOT NULL, diem_vo_dich INT NOT NULL, thang_bac_khi_vo_dich TINYINT(1) NOT NULL DEFAULT 0,
  FOREIGN KEY (bac) REFERENCES bac_rank(bac)
) ENGINE=InnoDB COMMENT='Thuong giai theo bac';
CREATE TABLE IF NOT EXISTS cau_hinh_bot (
  ma_bot TINYINT PRIMARY KEY, ten_do_kho VARCHAR(30) NOT NULL UNIQUE, cap_do_kho TINYINT NOT NULL, mo_ta VARCHAR(200)
) ENGINE=InnoDB COMMENT='Ba do kho Bot';
CREATE TABLE IF NOT EXISTS tham_so_he_thong (
  ten_tham_so VARCHAR(60) PRIMARY KEY, gia_tri INT NOT NULL, don_vi VARCHAR(20) NOT NULL, mo_ta VARCHAR(200)
) ENGINE=InnoDB COMMENT='Tham so luat va gioi han';
CREATE TABLE IF NOT EXISTS nguoi_choi (
  ma_nguoi_choi CHAR(36) PRIMARY KEY, ten_hien_thi VARCHAR(20) NOT NULL, bac_xep_hang CHAR(1) NOT NULL DEFAULT 'E', diem_xep_hang INT NOT NULL DEFAULT 0, diem_kinh_nghiem INT NOT NULL DEFAULT 0, cap_do TINYINT NOT NULL DEFAULT 1, so_tran_thang INT NOT NULL DEFAULT 0, so_tran_thua INT NOT NULL DEFAULT 0, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, lan_cuoi_hoat_dong DATETIME NULL,
  UNIQUE (ten_hien_thi), FOREIGN KEY (bac_xep_hang) REFERENCES bac_rank(bac), FOREIGN KEY (cap_do) REFERENCES cap_do(cap_do)
) ENGINE=InnoDB COMMENT='Nguoi choi va diem';
CREATE TABLE IF NOT EXISTS tai_khoan (
  ma_nguoi_choi CHAR(36) PRIMARY KEY, ten_dang_nhap VARCHAR(30) NOT NULL UNIQUE,
  mat_khau_bam VARCHAR(128) NOT NULL, muoi_bam VARCHAR(32) NOT NULL,
  ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Tai khoan dang nhap';
CREATE TABLE IF NOT EXISTS phien_dang_nhap (
  ma_phien CHAR(36) PRIMARY KEY, ma_nguoi_choi CHAR(36) NOT NULL, ma_bam_khoa_phien VARCHAR(128) NOT NULL UNIQUE, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, het_han_luc DATETIME NOT NULL,
  FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Phien va khoa khoi phuc';
CREATE TABLE IF NOT EXISTS phong_choi (
  ma_phong VARCHAR(16) PRIMARY KEY, ma_chu_phong CHAR(36) NOT NULL, trang_thai ENUM('cho','dang_choi','dong') NOT NULL DEFAULT 'cho', che_do_thoi_gian ENUM('tu_do','tuy_chinh') NOT NULL DEFAULT 'tu_do', thoi_luong_giay SMALLINT UNSIGNED NULL, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, dong_luc DATETIME NULL,
  FOREIGN KEY (ma_chu_phong) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Phong choi';
CREATE TABLE IF NOT EXISTS phong_choi_thanh_vien (
  ma_phong VARCHAR(16) NOT NULL, ma_nguoi_choi CHAR(36) NOT NULL, phe_quan ENUM('X','O') NULL, da_san_sang TINYINT(1) NOT NULL DEFAULT 0, muon_choi_lai TINYINT(1) NOT NULL DEFAULT 0, vao_luc DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (ma_phong,ma_nguoi_choi), FOREIGN KEY (ma_phong) REFERENCES phong_choi(ma_phong), FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Thanh vien phong';
CREATE TABLE IF NOT EXISTS hang_doi_ghep_tran (
  ma_hang_doi BIGINT AUTO_INCREMENT PRIMARY KEY, ma_nguoi_choi CHAR(36) NOT NULL UNIQUE, loai_hang_doi ENUM('thuong','xep_hang') NOT NULL, bac_xep_hang CHAR(1) NULL, vao_luc DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (bac_xep_hang) REFERENCES bac_rank(bac), INDEX idx_hang_doi_fifo(loai_hang_doi,vao_luc)
) ENGINE=InnoDB COMMENT='Hang doi FIFO';
CREATE TABLE IF NOT EXISTS tran_dau (
  ma_tran CHAR(36) PRIMARY KEY, ma_xem VARCHAR(16) NOT NULL UNIQUE, che_do ENUM('xep_hang','thuong','may','giai') NOT NULL, ma_phong VARCHAR(16) NULL, ma_bot TINYINT NULL, nguoi_choi_x CHAR(36) NOT NULL, nguoi_choi_o CHAR(36) NULL, bac_x CHAR(1) NULL, bac_o CHAR(1) NULL, che_do_thoi_gian ENUM('nhanh_7_phut','tu_do','tuy_chinh') NOT NULL, thoi_luong_giay SMALLINT UNSIGNED NULL, thoi_gian_da_dung_x_ms INT UNSIGNED NOT NULL DEFAULT 0, thoi_gian_da_dung_o_ms INT UNSIGNED NOT NULL DEFAULT 0, trang_thai ENUM('dang_choi','tam_dung','ket_thuc','da_huy') NOT NULL DEFAULT 'dang_choi', ket_qua ENUM('X_THANG','O_THANG','HOA') NULL, ly_do_ket_thuc ENUM('nam_quan','day_ban','het_gio','so_sanh_thoi_gian','mat_ket_noi','roi_tran','bo_cuoc','da_huy') NULL, ma_nguoi_thang CHAR(36) NULL, phien_ban INT NOT NULL DEFAULT 0, bat_dau_luc DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, ket_thuc_luc DATETIME NULL,
  FOREIGN KEY (ma_phong) REFERENCES phong_choi(ma_phong), FOREIGN KEY (ma_bot) REFERENCES cau_hinh_bot(ma_bot), FOREIGN KEY (nguoi_choi_x) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (nguoi_choi_o) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (bac_x) REFERENCES bac_rank(bac), FOREIGN KEY (bac_o) REFERENCES bac_rank(bac), FOREIGN KEY (ma_nguoi_thang) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Tran dau va ban co';
CREATE TABLE IF NOT EXISTS khan_gia_xem_dau (
  ma_xem_dau BIGINT AUTO_INCREMENT PRIMARY KEY, ma_tran CHAR(36) NOT NULL, ma_nguoi_choi CHAR(36) NOT NULL UNIQUE, vao_luc DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (ma_tran) REFERENCES tran_dau(ma_tran), FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Khan gia chi doc';
CREATE TABLE IF NOT EXISTS nuoc_di (
  ma_nuoc_di BIGINT AUTO_INCREMENT PRIMARY KEY, ma_tran CHAR(36) NOT NULL, so_thu_tu SMALLINT UNSIGNED NOT NULL, ma_nguoi_choi CHAR(36) NULL, so_dong TINYINT UNSIGNED NOT NULL, so_cot TINYINT UNSIGNED NOT NULL, ma_yeu_cau VARCHAR(64) NULL, thoi_gian_ms INT UNSIGNED NULL, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (ma_tran,so_thu_tu), UNIQUE (ma_tran,so_dong,so_cot), FOREIGN KEY (ma_tran) REFERENCES tran_dau(ma_tran), FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Nuoc di 19x19';
CREATE TABLE IF NOT EXISTS tin_nhan (
  ma_tin_nhan BIGINT AUTO_INCREMENT PRIMARY KEY, ma_tran CHAR(36) NULL, ma_phong VARCHAR(16) NULL, ma_nguoi_gui CHAR(36) NOT NULL, noi_dung VARCHAR(300) NOT NULL, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (ma_tran) REFERENCES tran_dau(ma_tran), FOREIGN KEY (ma_phong) REFERENCES phong_choi(ma_phong), FOREIGN KEY (ma_nguoi_gui) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Tin nhan';
CREATE TABLE IF NOT EXISTS su_kien_ngat_ket_noi (
  ma_su_kien BIGINT AUTO_INCREMENT PRIMARY KEY, ma_tran CHAR(36) NOT NULL, ma_nguoi_choi CHAR(36) NOT NULL, mat_ket_noi_luc DATETIME NOT NULL, han_cho_luc DATETIME NOT NULL, ket_qua ENUM('dang_cho','khoi_phuc','xu_thua') NOT NULL DEFAULT 'dang_cho', khoi_phuc_luc DATETIME NULL,
  FOREIGN KEY (ma_tran) REFERENCES tran_dau(ma_tran), FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Mat ket noi 60 giay';
CREATE TABLE IF NOT EXISTS hinh_phat (
  ma_hinh_phat CHAR(36) PRIMARY KEY, ma_nguoi_choi CHAR(36) NOT NULL, ma_tran CHAR(36) NULL, cam_den_luc DATETIME NOT NULL, bat_buoc_dau_thuong TINYINT(1) NOT NULL DEFAULT 1, go_luc DATETIME NULL, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (ma_tran) REFERENCES tran_dau(ma_tran)
) ENGINE=InnoDB COMMENT='Hinh phat';
CREATE TABLE IF NOT EXISTS giai_dau (
  ma_giai_dau CHAR(36) PRIMARY KEY, ten_giai VARCHAR(100) NOT NULL, bac_xep_hang CHAR(1) NOT NULL, trang_thai ENUM('dang_ky','vong_bang','loai_truc_tiep','ket_thuc') NOT NULL DEFAULT 'dang_ky', so_nguoi_toi_da TINYINT NOT NULL DEFAULT 8, ma_nguoi_vo_dich CHAR(36) NULL, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, bat_dau_luc DATETIME NULL, ket_thuc_luc DATETIME NULL,
  FOREIGN KEY (bac_xep_hang) REFERENCES bac_rank(bac), FOREIGN KEY (ma_nguoi_vo_dich) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Giai dau 8 nguoi';
CREATE TABLE IF NOT EXISTS giai_dau_bang (
  ma_bang INT AUTO_INCREMENT PRIMARY KEY, ma_giai_dau CHAR(36) NOT NULL, ten_bang ENUM('A','B') NOT NULL, UNIQUE(ma_giai_dau,ten_bang), FOREIGN KEY (ma_giai_dau) REFERENCES giai_dau(ma_giai_dau)
) ENGINE=InnoDB COMMENT='Bang A B';
CREATE TABLE IF NOT EXISTS giai_dau_nguoi_choi (
  ma_giai_dau CHAR(36) NOT NULL, ma_nguoi_choi CHAR(36) NOT NULL, ma_bang INT NULL, diem_bang INT NOT NULL DEFAULT 0, so_tran_thang INT NOT NULL DEFAULT 0, so_tran_thua INT NOT NULL DEFAULT 0, thoi_gian_da_dung_ms BIGINT UNSIGNED NOT NULL DEFAULT 0, hang_trong_bang TINYINT NULL, thu_hang_cuoi ENUM('vo_dich','a_quan','ban_ket','bi_loai_vong_bang') NULL, bo_giai TINYINT(1) NOT NULL DEFAULT 0, dang_ky_luc DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY(ma_giai_dau,ma_nguoi_choi), FOREIGN KEY (ma_giai_dau) REFERENCES giai_dau(ma_giai_dau), FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (ma_bang) REFERENCES giai_dau_bang(ma_bang)
) ENGINE=InnoDB COMMENT='Nguoi tham gia giai';
CREATE TABLE IF NOT EXISTS giai_dau_tran (
  ma_tran_giai CHAR(36) PRIMARY KEY, ma_giai_dau CHAR(36) NOT NULL, vong ENUM('vong_bang','ban_ket','chung_ket') NOT NULL, ma_bang INT NULL, so_luot TINYINT NOT NULL DEFAULT 1, ma_nguoi_choi_1 CHAR(36) NOT NULL, ma_nguoi_choi_2 CHAR(36) NOT NULL, ma_tran CHAR(36) NULL UNIQUE, ma_nguoi_thang CHAR(36) NULL, ket_qua ENUM('nguoi_1_thang','nguoi_2_thang','ca_hai_bo_cuoc') NULL, han_vao_tran DATETIME NULL, san_sang_1_luc DATETIME NULL, san_sang_2_luc DATETIME NULL, trang_thai ENUM('cho','san_sang','dang_choi','xong') NOT NULL DEFAULT 'cho',
  FOREIGN KEY (ma_giai_dau) REFERENCES giai_dau(ma_giai_dau), FOREIGN KEY (ma_bang) REFERENCES giai_dau_bang(ma_bang), FOREIGN KEY (ma_tran) REFERENCES tran_dau(ma_tran), FOREIGN KEY (ma_nguoi_choi_1) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (ma_nguoi_choi_2) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (ma_nguoi_thang) REFERENCES nguoi_choi(ma_nguoi_choi)
) ENGINE=InnoDB COMMENT='Tran trong giai';
CREATE TABLE IF NOT EXISTS thong_bao (
  ma_thong_bao BIGINT AUTO_INCREMENT PRIMARY KEY, ma_nguoi_choi CHAR(36) NOT NULL, loai ENUM('goi_vao_tran_giai','bi_phat','len_cap','thang_hang') NOT NULL, noi_dung VARCHAR(300) NOT NULL, ma_tran_giai CHAR(36) NULL, han_luc DATETIME NULL, da_doc TINYINT(1) NOT NULL DEFAULT 0, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (ma_tran_giai) REFERENCES giai_dau_tran(ma_tran_giai)
) ENGINE=InnoDB COMMENT='Thong bao';
CREATE TABLE IF NOT EXISTS lich_su_diem_rank (
  ma_thay_doi BIGINT AUTO_INCREMENT PRIMARY KEY, ma_nguoi_choi CHAR(36) NOT NULL, ma_tran CHAR(36) NULL, ma_giai_dau CHAR(36) NULL, ly_do ENUM('thang','thua','thang_do_doi_thu_mat_ket_noi','thua_do_mat_ket_noi','thang_tran_giai','thuong_giai','thang_hang_do_vo_dich') NOT NULL, chenh_lech INT NOT NULL, diem_truoc INT NOT NULL, diem_sau INT NOT NULL, bac_truoc CHAR(1) NOT NULL, bac_sau CHAR(1) NOT NULL, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, co_thuong TINYINT NULL,
  FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (ma_tran) REFERENCES tran_dau(ma_tran), FOREIGN KEY (ma_giai_dau) REFERENCES giai_dau(ma_giai_dau), FOREIGN KEY (bac_truoc) REFERENCES bac_rank(bac), FOREIGN KEY (bac_sau) REFERENCES bac_rank(bac)
) ENGINE=InnoDB COMMENT='Lich su diem rank';
CREATE TABLE IF NOT EXISTS lich_su_xp (
  ma_thay_doi BIGINT AUTO_INCREMENT PRIMARY KEY, ma_nguoi_choi CHAR(36) NOT NULL, ma_tran CHAR(36) NOT NULL, chenh_lech INT NOT NULL, kinh_nghiem_sau INT NOT NULL, cap_do_sau TINYINT NOT NULL, ngay_tao DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(ma_tran,ma_nguoi_choi), FOREIGN KEY (ma_nguoi_choi) REFERENCES nguoi_choi(ma_nguoi_choi), FOREIGN KEY (ma_tran) REFERENCES tran_dau(ma_tran), FOREIGN KEY (cap_do_sau) REFERENCES cap_do(cap_do)
) ENGINE=InnoDB COMMENT='Lich su XP';

INSERT IGNORE INTO bac_rank VALUES ('A',1000,30,15),('B',750,20,10),('C',500,15,7),('D',250,10,5),('E',0,5,0);
INSERT IGNORE INTO cap_do VALUES (1,0,0),(2,100,0),(3,200,0),(4,300,0),(5,400,1),(6,500,1),(7,600,1),(8,700,1),(9,800,1),(10,900,1);
INSERT IGNORE INTO cau_hinh_bot VALUES (1,'De',1,'Nuoc di co ban'),(2,'Trung binh',2,'Uu tien chan'),(3,'Kho',3,'Heuristic');
INSERT IGNORE INTO tham_so_he_thong VALUES ('kich_thuoc_ban',19,'o','Ban co 19x19'),('so_quan_thang',5,'quan','Nam quan lien tiep'),('thoi_gian_khoi_phuc',60,'giay','Cua so khoi phuc'),('gioi_han_goi_tin',1048576,'byte','Frame toi da');

CREATE OR REPLACE VIEW v_bang_xep_hang AS SELECT ma_nguoi_choi,ten_hien_thi,bac_xep_hang,diem_xep_hang,diem_kinh_nghiem,cap_do FROM nguoi_choi;
CREATE OR REPLACE VIEW v_cap_dau_rank_24h AS SELECT a.ma_nguoi_choi AS nguoi_1,b.ma_nguoi_choi AS nguoi_2,COUNT(*) AS so_van FROM lich_su_diem_rank a JOIN lich_su_diem_rank b ON a.ma_tran=b.ma_tran AND a.ma_nguoi_choi<>b.ma_nguoi_choi WHERE a.ngay_tao >= NOW()-INTERVAL 24 HOUR GROUP BY a.ma_nguoi_choi,b.ma_nguoi_choi;
CREATE OR REPLACE VIEW v_bi_cam_rank AS SELECT ma_nguoi_choi,cam_den_luc,bat_buoc_dau_thuong FROM hinh_phat WHERE cam_den_luc>NOW() OR bat_buoc_dau_thuong=1;
CREATE OR REPLACE VIEW v_phong_dang_dau AS SELECT t.ma_tran,t.ma_xem,t.nguoi_choi_x,t.nguoi_choi_o,t.bac_x,t.bac_o,COUNT(k.ma_xem_dau) AS so_khan_gia FROM tran_dau t LEFT JOIN khan_gia_xem_dau k ON k.ma_tran=t.ma_tran WHERE t.trang_thai='dang_choi' GROUP BY t.ma_tran,t.ma_xem,t.nguoi_choi_x,t.nguoi_choi_o,t.bac_x,t.bac_o;

DROP TRIGGER IF EXISTS trg_cap_nhat_cap_do_xp;
DELIMITER $$
CREATE TRIGGER trg_cap_nhat_cap_do_xp BEFORE UPDATE ON nguoi_choi FOR EACH ROW BEGIN IF NEW.diem_kinh_nghiem<>OLD.diem_kinh_nghiem THEN SET NEW.cap_do=(SELECT MAX(cap_do) FROM cap_do WHERE xp_toi_thieu<=NEW.diem_kinh_nghiem); END IF; END$$
DELIMITER ;
DROP TRIGGER IF EXISTS trg_dang_ky_giai;
DELIMITER $$
CREATE TRIGGER trg_dang_ky_giai BEFORE INSERT ON giai_dau_nguoi_choi FOR EACH ROW BEGIN DECLARE cap_hien_tai TINYINT; DECLARE bac_nguoi CHAR(1); DECLARE bac_giai CHAR(1); DECLARE so_nguoi INT; SELECT cap_do,bac_xep_hang INTO cap_hien_tai,bac_nguoi FROM nguoi_choi WHERE ma_nguoi_choi=NEW.ma_nguoi_choi; SELECT bac_xep_hang,so_nguoi_toi_da INTO bac_giai,so_nguoi FROM giai_dau WHERE ma_giai_dau=NEW.ma_giai_dau AND trang_thai='dang_ky'; IF cap_hien_tai<5 OR so_nguoi IS NULL OR bac_nguoi<>bac_giai OR (SELECT COUNT(*) FROM giai_dau_nguoi_choi WHERE ma_giai_dau=NEW.ma_giai_dau)>=so_nguoi THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Khong du dieu kien dang ky giai'; END IF; END$$
DELIMITER ;
