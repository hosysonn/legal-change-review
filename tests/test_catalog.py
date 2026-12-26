"""Catalog upgrades are checked with small isolated data, never with neural models."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from src.catalog import apply_to_dataset, load_master, snapshot
from src.data import read_jsonl
from src.review_service import annotations, save_annotations
from src.weak_label import make_rows

PROJECT = Path(__file__).resolve().parents[1]


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        master = self.root / "data/legal_catalog"
        master.mkdir(parents=True)
        for name in ("current.jsonl", "catalog.json"):
            shutil.copyfile(PROJECT / "data/legal_catalog" / name, master / name)
        self.current, self.metadata = load_master(self.root)
        self.folder = self.root / "data/company_test"
        self.folder.mkdir()
        self.old_changes = copy.deepcopy(self.current[:8])
        for change in self.old_changes:
            change.pop("catalog_version", None)
        self.old_changes[2]["change_query"] = "Old query before correction"
        self.docs = [{"id":"D","document_id":"S","title":"Nội quy","section":"Nghỉ lễ",
                      "text":"Quốc khánh nghỉ hưởng nguyên lương.","synthetic":True}]
        for name, rows in (("changes", self.old_changes), ("documents", self.docs)):
            (self.folder / (name + ".jsonl")).write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        labels = make_rows(self.old_changes, self.docs)
        for row in labels:
            if row["query_type"] == "change" and row["change_id"] in ("VN-HR-001","VN-HR-003"):
                row.update(label="1", label_source="USER_REVIEW", annotator_id="WEB_USER",
                           reason="User note " + row["change_id"])
        save_annotations(self.folder, labels)

    def test_upgrade_backups_and_preserves_only_unchanged_judgments(self):
        original = (self.folder / "changes.jsonl").read_bytes()
        documents = (self.folder / "documents.jsonl").read_bytes()
        result = apply_to_dataset(self.root, self.folder)
        self.assertEqual(result["categories"], 120)
        self.assertEqual(result["pairs"], 240)
        self.assertEqual(result["preserved_reviews"], 1)
        self.assertEqual((Path(result["backup"]) / "changes.jsonl").read_bytes(), original)
        self.assertEqual((self.folder / "documents.jsonl").read_bytes(), documents)
        labels = {(r["change_id"],r["query_type"]):r for r in annotations(self.folder)}
        self.assertEqual(labels[("VN-HR-001","change")]["reason"], "User note VN-HR-001")
        self.assertNotEqual(labels[("VN-HR-003","change")]["label_source"], "USER_REVIEW")
        again = apply_to_dataset(self.root, self.folder)
        self.assertEqual(again["preserved_reviews"], 1)
        self.assertEqual(again["pairs"], 240)

    def test_reference_dates_and_scheduled_changes_are_separate(self):
        apply_to_dataset(self.root, self.folder)
        checked = snapshot(self.root, self.folder, today="2026-12-06")
        self.assertEqual(checked["mode"], "source_checked_snapshot")
        self.assertFalse(checked["requires_refresh"])
        self.assertTrue(all(row["effective_date"] <= checked["as_of"] for row in self.current))
        self.assertTrue(all(row["effective_date"] > checked["as_of"] for row in checked["upcoming"]))
        self.assertTrue(snapshot(self.root, self.folder, today="2027-01-01")["requires_refresh"])
        self.assertEqual(snapshot(self.root, self.folder, today="2027-01-01")["as_of"], "2026-12-06")

    def test_benchmarks_with_qrels_are_not_overwritten(self):
        path = self.folder / "changes.jsonl"
        before = path.read_bytes()
        (self.folder / "qrels.json").write_text("{}",encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "qrels"):
            apply_to_dataset(self.root, self.folder)
        self.assertEqual(path.read_bytes(), before)

    def test_new_topics_have_traceable_sources_and_topic_suggestions(self):
        samples = {
            "VN-HR-010":"Lương tối thiểu vùng và thang bảng lương.",
            "VN-HR-011":"Hợp đồng lao động điện tử và ký số qua eContract.",
            "VN-HR-012":"Tham gia bảo hiểm xã hội bắt buộc và đóng BHXH.",
            "VN-HR-013":"Nghỉ thai sản khi sinh con thứ hai.",
            "VN-HR-014":"Học nghề, tập nghề không thu học phí.",
            "VN-HR-015":"Bảo vệ dữ liệu cá nhân trong hồ sơ ứng viên.",
            "VN-HR-016":"Tuổi nghỉ hưu và chế độ hưu trí.",
            "VN-HR-017":"Loại hợp đồng lao động xác định thời hạn, bỏ hợp đồng mùa vụ.",
            "VN-HR-018":"Thông báo bảng kê trả lương và khấu trừ lương hằng tháng.",
            "VN-HR-019":"Nghỉ việc riêng hưởng nguyên lương khi cha nuôi, mẹ nuôi mất.",
            "VN-HR-020":"Phòng, chống quấy rối tình dục tại nơi làm việc trong nội quy.",
            "VN-HR-021":"Áp dụng hình thức kỷ luật sa thải khi tiết lộ bí mật kinh doanh.",
            "VN-HR-022":"Thời hiệu xử lý kỷ luật lao động 06 tháng và 12 tháng.",
            "VN-HR-023":"Trợ cấp thôi việc mỗi năm làm việc nửa tháng tiền lương.",
            "VN-HR-024":"Bảo vệ thai sản và lao động nuôi con dưới 12 tháng tuổi.",
            "VN-HR-025":"Tổ chức đối thoại định kỳ tại nơi làm việc hằng năm.",
            "VN-HR-026":"Chế độ ốm đau và mức trợ cấp ốm đau theo Luật BHXH 2024.",
            "VN-TAX-001":"Quy trình lập hóa đơn điện tử và hóa đơn từ máy tính tiền.",
            "VN-TAX-002":"Điều kiện khấu trừ thuế GTGT và chứng từ thanh toán không dùng tiền mặt.",
            "VN-TAX-003":"Cấp chứng từ khấu trừ thuế TNCN điện tử khi quyết toán thuế.",
            "VN-TAX-004":"Thời hạn lưu trữ chứng từ kế toán và sổ kế toán 10 năm.",
            "VN-DATA-001":"Lập hồ sơ đánh giá tác động và chuyển dữ liệu cá nhân ra nước ngoài.",
            "VN-DATA-002":"Thông báo sự cố vi phạm dữ liệu cá nhân trong thời hạn 72 giờ.",
            "VN-DATA-003":"Sử dụng chữ ký điện tử, chữ ký số và thông điệp dữ liệu.",
            "VN-DATA-004":"Chính sách an ninh mạng, an toàn thông tin và lưu trữ dữ liệu tại Việt Nam.",
            "VN-CORP-001":"Thẩm quyền người đại diện theo pháp luật và quản lý con dấu doanh nghiệp.",
            "VN-CORP-002":"Chấp thuận hợp đồng giao dịch với người có liên quan và xung đột lợi ích.",
            "VN-CORP-003":"Họp trực tuyến, bỏ phiếu điện tử và tỷ lệ thông qua nghị quyết.",
            "VN-CORP-004":"Lưu giữ tài liệu quản trị, sổ đăng ký cổ đông và công bố thông tin.",
            "VN-CM-001":"Bảo vệ thông tin người tiêu dùng và điều khoản hợp đồng theo mẫu.",
            "VN-CM-002":"Bán hàng trực tuyến, giao dịch từ xa và thương mại điện tử.",
            "VN-CM-003":"Chương trình khuyến mại, giảm giá tối đa 50% và thông báo khuyến mại.",
            "VN-CM-004":"Chính sách bảo hành sản phẩm và thu hồi sản phẩm khuyết tật.",
            "VN-IP-001":"Quyền tác giả, sở hữu trí tuệ đối với chương trình máy tính và phần mềm.",
            "VN-IP-002":"Bảo hộ bí mật kinh doanh và thỏa thuận bảo mật thông tin NDA.",
            "VN-IP-003":"Điều khoản phạt vi phạm hợp đồng thương mại và bồi thường thiệt hại.",
            "VN-IP-004":"Sự kiện bất khả kháng, đơn phương chấm dứt hợp đồng và giải quyết tranh chấp.",
            "VN-SE-001":"Huấn luyện an toàn vệ sinh lao động và khám sức khỏe định kỳ.",
            "VN-SE-002":"Nội quy phòng cháy chữa cháy PCCC và cứu nạn cứu hộ tại cơ sở.",
            "VN-SE-003":"Phân loại chất thải tại nguồn, chất thải nguy hại và bảo vệ môi trường.",
            "VN-SE-004":"Quy tắc ứng xử, phòng chống tham nhũng nội bộ và xung đột lợi ích.",
            "VN-TAX-005":"Chi phí được trừ thuế TNDN và kê khai giao dịch liên kết 30% EBITDA.",
            "VN-CORP-005":"Thời hạn góp vốn điều lệ 90 ngày và chuyển nhượng phần vốn góp.",
            "VN-PROC-001":"Quy trình đấu thầu, chỉ định thầu và lựa chọn nhà thầu qua mạng.",
            "VN-PROC-002":"Bảo đảm cạnh tranh, cấm thông thầu và chia nhỏ gói thầu mua sắm.",
            "VN-PROC-003":"Bảo lãnh thực hiện hợp đồng, sửa đổi hợp đồng và nghiệm thu thanh toán.",
            "VN-PROC-004":"Ngành nghề kinh doanh có điều kiện, chủ trương đầu tư và báo cáo đầu tư.",
            "VN-PROC-005":"Hành vi cạnh tranh không lành mạnh và quảng cáo so sánh thương mại."}
        from src.weak_label import STRONG_TERMS
        source_ids = set(self.metadata["source_ids"])
        for change in self.current[8:]:
            self.assertIn(change["current_source_id"], source_ids)
            sample_text = samples.get(change["id"])
            if not sample_text:
                terms = STRONG_TERMS.get(change["id"], ())
                self.assertTrue(terms, f"Missing STRONG_TERMS for {change['id']}")
                sample_text = change["display_name"] + " — " + ", ".join(terms)
            doc = dict(self.docs[0], text=sample_text)
            labels = make_rows([change],[doc])
            self.assertEqual({r["label"] for r in labels},{"1"},change["id"])
            self.assertTrue(change["review_note"])

