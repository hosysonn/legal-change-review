"""Generate transparent weak labels from topic rules and BM25 ranks."""
from __future__ import annotations

import argparse
import csv
import re
import unicodedata
from pathlib import Path

from .data import load_dataset
from .retrieval import BM25Index

QUERY_FIELDS = {"change": "change_query", "verbatim": "new_text"}

STRONG_TERMS = {
    "VN-HR-001": ("quoc khanh",),
    "VN-HR-002": ("don phuong cham dut", "bao truoc"),
    "VN-HR-003": ("tu y bo viec", "sa thai"),
    "VN-HR-005": ("thanh toan khi cham dut", "thoi han thanh toan"),
    "VN-HR-006": ("thu viec", "180 ngay", "quan ly doanh nghiep"),
    "VN-HR-007": ("lam them gio", "tang ca"),
    "VN-HR-008": ("phuong an su dung lao dong", "co cau lai"),
    "VN-HR-009": ("cho thoi viec", "thay doi co cau", "ly do kinh te"),
}
RELATED_TERMS = {
    "VN-HR-001": ("ngay le", "nghi le"),
    "VN-HR-002": ("nghi viec", "cham dut"),
    "VN-HR-003": ("ky luat", "don phuong cham dut"),
    "VN-HR-005": ("nghi viec", "luong chua tra", "thanh toan"),
    "VN-HR-006": ("tuyen dung", "thu viec"),
    "VN-HR-007": ("gio cong", "lam them"),
    "VN-HR-008": ("su dung lao dong", "nhan su"),
    "VN-HR-009": ("thoi viec", "nghi viec"),
}


# Additional source-backed categories; these are lexical suggestions, not legal judgments.
STRONG_TERMS.update({
    "VN-HR-010": ("luong toi thieu", "thang bang luong"),
    "VN-HR-011": ("hop dong lao dong dien tu", "econtract", "ky so"),
    "VN-HR-012": ("bao hiem xa hoi bat buoc", "bhxh", "dong bao hiem xa hoi"),
    "VN-HR-013": ("nghi thai san", "sinh con thu hai", "che do thai san"),
    "VN-HR-014": ("hoc nghe", "tap nghe", "hoc phi"),
    "VN-HR-015": ("du lieu ca nhan", "ho so ung vien", "ho so nhan su"),
    "VN-HR-016": ("tuoi nghi huu", "nghi huu", "huu tri"),
    "VN-HR-017": ("loai hop dong lao dong", "hop dong mua vu", "xac dinh thoi han"),
    "VN-HR-018": ("bang ke tra luong", "phieu luong", "khau tru luong"),
    "VN-HR-019": ("nghi viec rieng", "cha nuoi", "me nuoi", "con nuoi"),
    "VN-HR-020": ("quay roi tinh duc", "phong chong quay roi"),
    "VN-HR-021": ("ky luat sa thai", "hinh thuc sa thai", "tiet lo bi mat"),
    "VN-HR-022": ("thoi hieu xu ly ky luat", "thoi hieu ky luat"),
    "VN-HR-023": ("tro cap thoi viec", "nua thang tien luong"),
    "VN-HR-024": ("bao ve thai san", "nuoi con duoi 12 thang", "mang thai tu thang thu 7"),
    "VN-HR-025": ("doi thoai tai noi lam viec", "doi thoai dinh ky", "quy che dan chu"),
    "VN-HR-026": ("che do om dau", "tro cap om dau", "nghi om dau"),
    "VN-TAX-001": ("hoa don dien tu", "may tinh tien", "thoi diem lap hoa don"),
    "VN-TAX-002": ("khau tru thue gtgt", "khong dung tien mat", "thue gia tri gia tang"),
    "VN-TAX-003": ("chung tu khau tru thue", "thue tncn", "quyet toan thue"),
    "VN-TAX-004": ("luu tru chung tu", "so ke toan", "tai lieu ke toan"),
    "VN-DATA-001": ("danh gia tac dong", "chuyen du lieu ca nhan", "du lieu ra nuoc ngoai"),
    "VN-DATA-002": ("vi pham du lieu ca nhan", "72 gio", "lo lot du lieu"),
    "VN-DATA-003": ("chu ky dien tu", "chu ky so", "thong diep du lieu"),
    "VN-DATA-004": ("an ninh mang", "an toan thong tin", "luu tru du lieu tai viet nam"),
    "VN-CORP-001": ("nguoi dai dien theo phap luat", "con dau doanh nghiep", "quan ly con dau"),
    "VN-CORP-002": ("nguoi co lien quan", "giao dich ben lien quan", "xung dot loi ich"),
    "VN-CORP-003": ("hop truc tuyen", "bo phieu dien tu", "thong qua nghi quyet"),
    "VN-CORP-004": ("luu giu tai lieu", "so dang ky co dong", "cong bo thong tin", "chu so huu huong loi"),
    "VN-CM-001": ("thong tin nguoi tieu dung", "hop dong theo mau", "dieu kien giao dich chung"),
    "VN-CM-002": ("giao dich tu xa", "ban hang truc tuyen", "thuong mai dien tu"),
    "VN-CM-003": ("khuyen mai", "giam gia toi da", "thong bao khuyen mai"),
    "VN-CM-004": ("bao hanh san pham", "san pham khuyet tat", "thu hoi san pham"),
    "VN-IP-001": ("quyen tac gia", "chuong trinh may tinh", "so huu tri tue"),
    "VN-IP-002": ("bi mat kinh doanh", "thoa thuan bao mat", "nda"),
    "VN-IP-003": ("phat vi pham", "boi thuong thiet hai", "hop dong thuong mai"),
    "VN-IP-004": ("bat kha khang", "giai quyet tranh chap", "don phuong cham dut hop dong"),
    "VN-SE-001": ("an toan ve sinh lao dong", "huan luyen atvsld", "kham suc khoe dinh ky"),
    "VN-SE-002": ("phong chay chua chay", "cuu nan cuu ho", "pccc"),
    "VN-SE-003": ("phan loai chat thai", "chat thai nguy hai", "bao ve moi truong"),
    "VN-SE-004": ("phong chong tham nhung", "quy tac ung xu", "xung dot loi ich"),
    "VN-TAX-005": ("thue tndn", "giao dich lien ket", "chi phi duoc tru"),
    "VN-CORP-005": ("gop von dieu le", "chuyen nhuong phan von gop", "90 ngay"),
    "VN-PROC-001": ("dau thau", "chi dinh thau", "lua chon nha thau"),
    "VN-PROC-002": ("thong thau", "bao dam canh tranh", "chia nho goi thau"),
    "VN-PROC-003": ("bao lanh thuc hien hop dong", "nghiem thu thanh toan", "sua doi hop dong"),
    "VN-PROC-004": ("kinh doanh co dieu kien", "chu truong dau tu", "bao cao dau tu"),
    "VN-PROC-005": ("canh tranh khong lanh manh", "quang cao so sanh", "quang cao thuong mai"),
    # Balanced 120-topic expansion across 7 enterprise domains
    "VN-TAX-006": ("may tinh tien", "ket noi du lieu thue", "ban le"),
    "VN-TAX-007": ("hoa don lap sai", "hoa don dieu chinh", "hoa don thay the"),
    "VN-TAX-008": ("hoan thue gtgt", "300 trieu", "thue suat 5%"),
    "VN-TAX-009": ("thue suat 0%", "dich vu xuat khau", "tieu dung ngoai viet nam"),
    "VN-TAX-010": ("ke toan truong", "thu quy", "bat kiem nhiem"),
    "VN-TAX-011": ("kiem ke tai san", "bao cao tai chinh nam", "90 ngay"),
    "VN-TAX-012": ("xac dinh gia giao dich lien ket", "ho so quoc gia", "gia chuyen nhuong"),
    "VN-TAX-013": ("thue nha thau", "nha cung cap nuoc ngoai", "fct"),
    "VN-TAX-014": ("chi phuc loi", "cong tac phi", "chi trang phuc"),
    "VN-TAX-015": ("chung tu ke toan dien tu", "ky so phieu chi", "so ke toan dien tu"),
    "VN-CORP-006": ("co dong so huu tu 5%", "nhom co dong", "5% co phan"),
    "VN-CORP-007": ("uy ban kiem toan", "thanh vien doc lap hdqt", "20%"),
    "VN-CORP-008": ("trach nhiem nguoi quan ly", "khoi kien nguoi quan ly", "trung thuc can trong"),
    "VN-CORP-009": ("chia co tuc", "phan phoi loi nhuan", "mua lai co phan"),
    "VN-CORP-010": ("thay doi noi dung dang ky doanh nghiep", "thong bao thay doi", "10 ngay"),
    "VN-CORP-011": ("tam ngung kinh doanh", "giai the doanh nghiep", "cham dut chi nhanh"),
    "VN-CORP-012": ("chao ban co phan", "tang von dieu le", "trai phieu rieng le", "5 lan von chu so huu"),
    "VN-CORP-013": ("sap nhap doanh nghiep", "hop nhat doanh nghiep", "chuyen doi loai hinh"),
    "VN-CORP-014": ("hoi dong thanh vien", "chu tich cong ty", "50% tong gia tri tai san"),
    "VN-CORP-015": ("dai hoi dong co dong thuong nien", "thong bao moi hop", "21 ngay"),
    "VN-DATA-005": ("su dong y", "rut lai su dong y", "im lang khong la dong y"),
    "VN-DATA-006": ("du lieu ca nhan nhay cam", "sinh trac hoc", "van tay khuon mat"),
    "VN-DATA-007": ("quyen cua chu the du lieu", "xoa du lieu ca nhan", "han che xu ly"),
    "VN-DATA-008": ("du lieu ca nhan cua tre em", "nguoi giam ho", "du 7 tuoi"),
    "VN-DATA-009": ("hop dong xu ly du lieu", "ben xu ly du lieu", "dpa"),
    "VN-DATA-010": ("hop dong dien tu", "thong diep du lieu", "giao ket truc tuyen"),
    "VN-DATA-011": ("chuyen doi tu ban giay", "so hoa ho so", "gia tri phap ly ban goc"),
    "VN-DATA-012": ("chung thu chu ky so", "dau thoi gian", "usb token"),
    "VN-DATA-013": ("cap do an toan he thong thong tin", "lo hong bao mat", "sao luu du phong"),
    "VN-DATA-014": ("tiep thi truc tiep", "tin nhan rac", "tu choi nhan quang cao"),
    "VN-PROC-006": ("chi dinh thau rut gon", "chao hang canh tranh", "mua sam truc tiep"),
    "VN-PROC-007": ("ho so du thau", "nhan hieu xuat xu", "han che canh tranh"),
    "VN-PROC-008": ("giai quyet kien nghi", "cam tham gia dau thau", "kien nghi nha thau"),
    "VN-PROC-009": ("nha thau phu", "chuyen nhuong thau", "ke hoach lua chon nha thau"),
    "VN-PROC-010": ("dieu chinh du an dau tu", "ky quy bao dam", "24 thang"),
    "VN-PROC-011": ("gop von mua co phan", "nha dau tu nuoc ngoai", "m&a"),
    "VN-PROC-012": ("tap trung kinh te", "thong bao tap trung kinh te", "uy ban canh tranh"),
    "VN-PROC-013": ("thoa thuan han che canh tranh", "an dinh gia", "chia thi truong"),
    "VN-PROC-014": ("vi tri thong linh thi truong", "lam dung vi tri thong linh", "30% thi phan"),
    "VN-CM-005": ("nguoi tieu dung de bi ton thuong", "nguoi cao tuoi", "uu tien giai quyet"),
    "VN-CM-006": ("nen tang so trung gian", "nguoi co anh huong", "kol"),
    "VN-CM-007": ("dich vu cung cap lien tuc", "tu dong gia han", "goi thue bao"),
    "VN-CM-008": ("ban hang ngoai tru so", "ban hang tan cua", "03 ngay lam viec"),
    "VN-CM-009": ("thuong luong hoa giai", "trach nhiem chung minh", "07 ngay lam viec"),
    "VN-CM-010": ("khuyen mai may rui", "quay so trung thuong", "boc tham"),
    "VN-CM-011": ("120 ngay", "thoi gian giam gia", "niem yet gia"),
    "VN-CM-012": ("quang cao truc tuyen", "nguoi chuyen tai quang cao", "quang cao xuyen bien gioi", "kol"),
    "VN-CM-013": ("truy xuat nguon goc", "ho chieu so san pham", "chat luong hang hoa", "nhan dien tu"),
    "VN-IP-005": ("sang che", "giai phap huu ich", "thu lao tac gia"),
    "VN-IP-006": ("dang ky nhan hieu", "nhan hieu am thanh", "5 nam khong su dung"),
    "VN-IP-007": ("li xang", "ma nguon mo", "chuyen nhuong quyen shtt"),
    "VN-IP-008": ("go bo noi dung vi pham ban quyen", "doanh nghiep trung gian", "ban quyen noi dung so"),
    "VN-IP-009": ("tri tue nhan tao", "gan nhan ai", "ai rui ro cao"),
    "VN-IP-010": ("tai san so", "tai san ma hoa", "tai san ao"),
    "VN-IP-011": ("thu nghiem co kiem soat", "sandbox", "cong nghe so moi"),
    "VN-IP-012": ("so huu du lieu", "san pham cong nghe so", "du lieu huan luyen"),
    "VN-SE-005": ("bao hiem that nghiep", "dang ky lao dong", "khai bao tai nan lao dong", "boi thuong tai nan lao dong"),
    "VN-SE-006": ("kiem dinh an toan", "quan trac moi truong lao dong", "thiet bi nghiem ngat"),
    "VN-SE-007": ("sac xe dien", "an toan dien", "ngan chay lan"),
    "VN-SE-008": ("nghiem thu pccc", "bao hiem chay no bat buoc", "doi pccc co so"),
    "VN-SE-009": ("giay phep moi truong", "dang ky moi truong", "danh gia tac dong moi truong"),
    "VN-SE-010": ("trach nhiem mo rong cua nha san xuat", "epr", "tai che bao bi"),
    "VN-SE-011": ("kiem ke khi nha kinh", "phat thai carbon", "thi truong carbon"),
    "VN-SE-012": ("to cao noi bo", "whistleblowing", "qua tang doi tac"),
})
RELATED_TERMS.update({
    "VN-HR-010": ("tien luong", "luong thang", "luong gio"),
    "VN-HR-011": ("hop dong", "chu ky", "dinh danh"),
    "VN-HR-012": ("bao hiem", "cong tac vien", "khong tron thoi gian"),
    "VN-HR-013": ("sinh con", "mang thai", "lao dong nu"),
    "VN-HR-014": ("dao tao", "tuyen dung", "chi phi dao tao"),
    "VN-HR-015": ("tuyen dung", "luu tru", "ho so", "giam sat"),
    "VN-HR-016": ("cham dut hop dong", "nam sinh", "thoi diem nghi"),
    "VN-HR-017": ("hop dong lao dong", "36 thang", "het han hop dong"),
    "VN-HR-018": ("tra luong", "chuyen khoan", "ngan hang", "tien luong"),
    "VN-HR-019": ("ket hon", "nghi khong luong", "nghi hieu", "tang che"),
    "VN-HR-020": ("noi quy lao dong", "xu ly vi pham", "khieu nai"),
    "VN-HR-021": ("sa thai", "ky luat lao dong", "bi mat kinh doanh", "so huu tri tue"),
    "VN-HR-022": ("ky luat lao dong", "60 ngay", "quyet dinh ky luat"),
    "VN-HR-023": ("thoi viec", "bao hiem that nghiep", "cham dut hop dong"),
    "VN-HR-024": ("lao dong nu", "lam dem", "cong tac xa", "thai san"),
    "VN-HR-025": ("doi thoai", "cong doan", "dai dien nguoi lao dong"),
    "VN-HR-026": ("om dau", "bao hiem xa hoi", "nghi om", "bhxh"),
    "VN-TAX-001": ("hoa don", "ke toan", "ban hang", "thue"),
    "VN-TAX-002": ("thanh toan", "chuyen khoan", "tam ung", "mua sam"),
    "VN-TAX-003": ("thu nhap ca nhan", "khau tru thue", "thue"),
    "VN-TAX-004": ("bao cao tai chinh", "luu tru", "ke toan", "chung tu"),
    "VN-DATA-001": ("du lieu ca nhan", "bao mat", "dam may", "doi tac"),
    "VN-DATA-002": ("su co bao mat", "ro ri", "an toan thong tin", "bao cao su co"),
    "VN-DATA-003": ("giao dich dien tu", "van thu", "so hoa", "ky duyet"),
    "VN-DATA-004": ("he thong thong tin", "bao mat", "tai khoan", "nhat ky"),
    "VN-CORP-001": ("dieu le", "tham quyen ky", "con dau", "chu ky so"),
    "VN-CORP-002": ("phe duyet", "hoi dong quan tri", "dai hoi dong co dong", "hop dong"),
    "VN-CORP-003": ("nghi quyet", "bieu quyet", "cuoc hop", "dieu le"),
    "VN-CORP-004": ("dieu le", "bien ban hop", "ho so phap ly", "co dong"),
    "VN-CM-001": ("nguoi tieu dung", "dieu khoan dich vu", "khach hang", "hop dong mau"),
    "VN-CM-002": ("doi tra", "hoan tien", "giao hang", "khieu nai khach hang"),
    "VN-CM-003": ("giam gia", "uu dai", "ban hang", "so cong thuong"),
    "VN-CM-004": ("bao hanh", "hang loi", "doi tra", "thu hoi"),
    "VN-IP-001": ("ma nguon", "phan mem", "tac pham", "ban quyen"),
    "VN-IP-002": ("bao mat thong tin", "bi mat cong nghe", "thong tin mat", "canh tranh"),
    "VN-IP-003": ("vi pham hop dong", "muc phat", "boi thuong", "8%"),
    "VN-IP-004": ("mien trach nhiem", "trong tai", "toa an", "cham dut hop dong"),
    "VN-SE-001": ("tai nan lao dong", "bao ho lao dong", "an toan lao dong", "suc khoe"),
    "VN-SE-002": ("chua chay", "thoat nan", "bao chay", "an toan chay no"),
    "VN-SE-003": ("rac thai", "chat thai", "giay phep moi truong", "moi truong"),
    "VN-SE-004": ("hoi lo", "qua tang", "to giac", "kiem soat noi bo"),
    "VN-TAX-005": ("thu nhap doanh nghiep", "lai vay", "ebitda", "chi phi hop le"),
    "VN-CORP-005": ("von dieu le", "co dong sang lap", "tang von", "phan von gop"),
    "VN-PROC-001": ("mua sam", "nha cung cap", "chao hang canh tranh", "dau thau qua mang"),
    "VN-PROC-002": ("gian lan", "nha thau", "goi thau", "mua sam"),
    "VN-PROC-003": ("bao dam thuc hien", "phu luc hop dong", "nghiem thu", "nha cung cap"),
    "VN-PROC-004": ("du an dau tu", "giay phep con", "fdi", "dau tu"),
    "VN-PROC-005": ("quang cao", "marketing", "doi thu canh tranh", "truyen thong"),
    # Balanced 120-topic expansion
    "VN-TAX-006": ("pos", "hoa don dien tu", "doanh thu"),
    "VN-TAX-007": ("bien ban dieu chinh", "hoa don", "sai sot"),
    "VN-TAX-008": ("hoan thue", "xuat khau", "thue gtgt"),
    "VN-TAX-009": ("xuat khau", "khach hang nuoc ngoai", "gtgt"),
    "VN-TAX-010": ("quy che tai chinh", "chung tu chi", "ke toan"),
    "VN-TAX-011": ("tai san co dinh", "ton kho", "kiem toan"),
    "VN-TAX-012": ("cong ty me", "tap doan", "giao dich lien ket"),
    "VN-TAX-013": ("phan mem nuoc ngoai", "quang cao nuoc ngoai", "khau tru thue"),
    "VN-TAX-014": ("phu cap", "chi phi duoc tru", "quyet toan"),
    "VN-TAX-015": ("erp", "chu ky so", "phieu thu chi"),
    "VN-CORP-006": ("co dong", "dieu le", "trieu tap hop"),
    "VN-CORP-007": ("ban kiem soat", "hoi dong quan tri", "quan tri cong ty"),
    "VN-CORP-008": ("boi thuong", "nguoi quan ly", "giam doc"),
    "VN-CORP-009": ("co tuc", "loi nhuan", "co phan"),
    "VN-CORP-010": ("dang ky kinh doanh", "nguoi dai dien", "nganh nghe"),
    "VN-CORP-011": ("tam ngung", "chi nhanh", "giai the"),
    "VN-CORP-012": ("co phan", "tang von", "co dong hien huu"),
    "VN-CORP-013": ("chia tach", "sap nhap", "chu no"),
    "VN-CORP-014": ("cong ty tnhh", "bieu quyet", "ban tai san"),
    "VN-CORP-015": ("dai hoi dong co dong", "moi hop", "tai lieu hop"),
    "VN-DATA-005": ("quyen rieng tu", "opt-in", "thu thap du lieu"),
    "VN-DATA-006": ("cham cong", "suc khoe", "ma hoa"),
    "VN-DATA-007": ("yeu cau xoa", "tra cuu du lieu", "72 gio"),
    "VN-DATA-008": ("tre em", "cha me", "nguoi phu thuoc"),
    "VN-DATA-009": ("thue ngoai", "saas", "doi tac"),
    "VN-DATA-010": ("ky dien tu", "giao dich dien tu", "hop dong"),
    "VN-DATA-011": ("scan", "van thu", "ban dien tu"),
    "VN-DATA-012": ("chu ky so", "thu hoi", "ky duyet"),
    "VN-DATA-013": ("an toan thong tin", "mfa", "bao mat"),
    "VN-DATA-014": ("telesales", "email quang cao", "opt-out"),
    "VN-PROC-006": ("chi dinh thau", "mua sam", "goi thau"),
    "VN-PROC-007": ("hsmt", "tieu chuan ky thuat", "cham thau"),
    "VN-PROC-008": ("kien nghi", "gian lan", "nha thau"),
    "VN-PROC-009": ("nha thau", "thi cong", "giao thau"),
    "VN-PROC-010": ("du an dau tu", "irc", "tien do"),
    "VN-PROC-011": ("fdi", "chuyen nhuong co phan", "50%"),
    "VN-PROC-012": ("sap nhap", "thi phan", "canh tranh"),
    "VN-PROC-013": ("dai ly", "phan phoi", "gia ban lai"),
    "VN-PROC-014": ("doc quyen", "chiet khau", "thi phan"),
    "VN-CM-005": ("cham soc khach hang", "khieu nai", "tre em"),
    "VN-CM-006": ("livestream", "tai tro", "quang cao"),
    "VN-CM-007": ("thue bao", "huy dich vu", "hoan phi"),
    "VN-CM-008": ("su kien ban hang", "huy don", "10 trieu"),
    "VN-CM-009": ("khieu nai khach hang", "tranh chap", "chung minh"),
    "VN-CM-010": ("trung thuong", "the le", "so cong thuong"),
    "VN-CM-011": ("giam gia", "khuyen mai", "gia goc"),
    "VN-CM-012": ("dai ly", "nha phan phoi", "cham dut"),
    "VN-CM-013": ("giao hang", "hang loi", "nghiem thu"),
    "VN-IP-005": ("r&d", "tac gia", "sang che"),
    "VN-IP-006": ("nhan hieu", "logo", "thuong hieu"),
    "VN-IP-007": ("ban quyen phan mem", "open source", "cap phep"),
    "VN-IP-008": ("ban quyen", "hinh anh", "website"),
    "VN-IP-009": ("thue mat bang", "dieu chinh gia", "hop dong dai han"),
    "VN-IP-010": ("cham thanh toan", "lai suat", "cong no"),
    "VN-IP-011": ("ky quy", "bao lanh", "cong no"),
    "VN-IP-012": ("cong no qua han", "khoi kien", "tranh chap"),
    "VN-SE-005": ("tai nan lao dong", "benh nghe nghiep", "tro cap"),
    "VN-SE-006": ("thang may", "xe nang", "ppe"),
    "VN-SE-007": ("nha xuong", "pin lithium", "loi thoat nan"),
    "VN-SE-008": ("chay no", "pccc", "bao hiem"),
    "VN-SE-009": ("nuoc thai", "khi thai", "bao cao moi truong"),
    "VN-SE-010": ("bao bi", "tai che", "nhap khau"),
    "VN-SE-011": ("nang luong", "khi nha kinh", "moi truong"),
    "VN-SE-012": ("dao duc kinh doanh", "xung dot loi ich", "hoi lo"),
})


def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.casefold())
    plain = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(plain.replace("đ", "d").split())


def make_rows(changes: list[dict], documents: list[dict], candidate_depth: int = 10) -> list[dict]:
    index = BM25Index(documents)
    output = []
    for change in changes:
        strong = STRONG_TERMS.get(change["id"], ())
        related = RELATED_TERMS.get(change["id"], ())
        for query_type, field in QUERY_FIELDS.items():
            ranking = index.score(change[field])
            rank_by_id = {doc_id: rank for rank, (doc_id, _) in enumerate(ranking, 1)}
            for doc in documents:
                text = normalize(doc["text"] + " " + doc["title"] + " " + doc["section"])
                strong_hits = [term for term in strong if re.search(r"(?<!\w)" + re.escape(normalize(term)) + r"(?!\w)", text)]
                related_hits = [term for term in related if re.search(r"(?<!\w)" + re.escape(normalize(term)) + r"(?!\w)", text)]
                rank = rank_by_id[doc["id"]]
                if strong_hits:
                    label = "1"
                    confidence = min(0.96, 0.82 + 0.04 * (len(strong_hits) - 1))
                    reason = "Khớp cụm chủ đề: " + ", ".join(strong_hits)
                elif related_hits or rank <= candidate_depth:
                    label = "uncertain"
                    confidence = 0.58 if related_hits else 0.52
                    evidence = related_hits if related_hits else ["Thứ hạng BM25 " + str(rank)]
                    reason = "Chưa chắc; có tín hiệu chủ đề hoặc thứ hạng: " + ", ".join(evidence)
                else:
                    label = "0"
                    confidence = 0.68
                    reason = "Chưa khớp cụm chủ đề mạnh và nằm ngoài BM25 top-" + str(candidate_depth)
                output.append({
                    "pair_id": change["id"] + "__" + query_type + "__" + doc["id"],
                    "change_id": change["id"],
                    "query_type": query_type,
                    "change_name": change.get("change_name", change["id"]),
                    "passage_id": doc["id"],
                    "document_id": doc["document_id"],
                    "passage_title": doc["title"],
                    "label": label,
                    "confidence": f"{confidence:.2f}",
                    "reason": reason,
                    "label_source": "WEAK_LABELER_RULES_BM25_V2",
                    "annotator_id": "AI_ASSISTED_WEAK_LABELER",
                    "adjudication_status": "machine_generated_not_human_reviewed",
                })
    return output


def write_csv(rows: list[dict], output: Path) -> None:
    if not rows:
        raise ValueError("No annotation pairs to write")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidate-depth", type=int, default=10)
    args = parser.parse_args()
    if args.candidate_depth < 1:
        parser.error("--candidate-depth must be positive")
    changes, documents, _ = load_dataset(args.data)
    if args.output.exists():
        with args.output.open(encoding="utf-8-sig", newline="") as stream:
            previous = list(csv.DictReader(stream))
        if any(r.get("label_source") == "USER_REVIEW" or r.get("annotator_id") == "WEB_USER"
               for r in previous):
            parser.error("Output contains user reviews. Choose a new --output to preserve them.")
    rows = make_rows(changes, documents, args.candidate_depth)
    write_csv(rows, args.output)
    counts = {label: sum(row["label"] == label for row in rows) for label in ("1", "0", "uncertain")}
    print(f"Wrote {len(rows)} weak labels to {args.output}: {counts}")
    print("These are machine-generated candidates, not expert-verified qrels.")


if __name__ == "__main__":
    main()

