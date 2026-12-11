# -*- coding: utf-8 -*-
"""dust-ex-check 单元测试。"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "dust_ex_check.py")
EXAMPLES = os.path.join(ROOT, "examples")
sys.path.insert(0, ROOT)

import dust_ex_check as m  # noqa: E402

# 两份法规原文摘录（应急管理部令第10号第十一条等，逐字照抄官方公布文本）
LAW10_TEXT = (
    "第十一条 存在粉尘爆炸危险的工贸企业有下列情形之一的，应当判定为重大事故隐患： "
    "（一）粉尘爆炸危险场所设置在非框架结构的多层建(构)筑物内，或者粉尘爆炸危险场所内设有员工宿舍、"
    "会议室、办公室、休息室等人员聚集场所的； （二）不同类别的可燃性粉尘、可燃性粉尘与可燃气体等易加剧"
    "爆炸危险的介质共用一套除尘系统，或者不同建（构）筑物、不同防火分区共用一套除尘系统、除尘系统互联互通的； "
    "（三）干式除尘系统未采取泄爆、惰化、抑爆等任一种爆炸防控措施的； （四）铝镁等金属粉尘除尘系统采用正压"
    "除尘方式，或者其他可燃性粉尘除尘系统采用正压吹送粉尘时，未采取火花探测消除等防范点燃源措施的； "
    "（五）除尘系统采用重力沉降室除尘，或者采用干式巷道式构筑物作为除尘风道的； （六）铝镁等金属粉尘、"
    "木质粉尘的干式除尘系统未设置锁气卸灰装置的； （七）除尘器、收尘仓等划分为20区的粉尘爆炸危险场所"
    "电气设备不符合防爆要求的； （八）粉碎、研磨、造粒等易产生机械点燃源的工艺设备前，未设置铁、石等"
    "杂物去除装置，或者木制品加工企业与砂光机连接的风管未设置火花探测消除装置的； （九）遇湿自燃金属粉尘"
    "收集、堆放、储存场所未采取通风等防止氢气积聚措施，或者干式收集、堆放、储存场所未采取防水、防潮措施的； "
    "（十）未落实粉尘清理制度，造成作业现场积尘严重的。 "
    "第十四条 本标准所列情形中直接关系生产安全的监控、报警、防护等设施、设备、装置，应当保证正常运行、使用，"
    "失效或者无效均判定为重大事故隐患。"
)

LAW6_TEXT = (
    "第十一条 （节选）粉尘涉爆企业应当在粉尘爆炸较大危险因素的工艺、场所、设施设备和岗位，设置安全警示标志。 "
    "第十五条 粉尘涉爆企业应当按照《粉尘防爆安全规程》等有关国家标准或者行业标准规定，将粉尘爆炸危险场所"
    "除尘系统按照不同工艺分区域相对独立设置，可燃性粉尘不得与可燃气体等易加剧爆炸危险的介质共用一套除尘系统，"
    "不同防火分区的除尘系统禁止互联互通。存在粉尘爆炸危险的工艺设备应当采用泄爆、隔爆、惰化、抑爆、抗爆等"
    "一种或者多种控爆措施，但不得单独采取隔爆措施。禁止采用粉尘沉降室除尘或者采用巷道式构筑物作为除尘风道。"
    "铝镁等金属粉尘应当采用负压方式除尘，其他粉尘受工艺条件限制，采用正压方式吹送时，应当采取可靠的防范"
    "点燃源的措施。 采用干式除尘系统的粉尘涉爆企业应当按照《粉尘防爆安全规程》等有关国家标准或者行业标准规定，"
    "结合工艺实际情况，安装使用锁气卸灰、火花探测熄灭、风压差监测等装置，以及相关安全设备的监测预警信息系统，"
    "加强对可能存在点燃源和粉尘云的粉尘爆炸危险场所的实时监控。铝镁等金属粉尘湿式除尘系统应当安装与打磨抛光"
    "设备联锁的液位、流速监测报警装置，并保持作业场所和除尘器本体良好通风，防止氢气积聚，及时规范清理沉淀的"
    "粉尘泥浆。 "
    "第十八条 粉尘涉爆企业应当按照《粉尘防爆安全规程》等有关国家标准或者行业标准，制定并严格落实粉尘爆炸"
    "危险场所的粉尘清理制度，明确清理范围、清理周期、清理方式和责任人员，并在相关粉尘爆炸危险场所醒目位置张贴。"
    "相关责任人员应当定期清理粉尘并如实记录，确保可能积尘的粉尘作业区域和设备设施全面及时规范清理。"
    "粉尘作业区域应当保证每班清理。 "
    "铝镁等金属粉尘和镁合金废屑的收集、贮存等处置环节，应当避免粉尘废屑大量堆积或者装袋后多层堆垛码放；"
    "需要临时存放的，应当设置相对独立的暂存场所，远离作业现场等人员密集场所，并采取防水防潮、通风、氢气监测等"
    "必要的防火防爆措施。含水镁合金废屑应当优先采用机械压块处理方式，镁合金粉尘应当优先采用大量水浸泡方式暂存。"
)


def codes_of(findings, code=None, level=None):
    out = []
    for f in findings:
        if level is not None and f["level"] != level:
            continue
        if code is not None and f["code"] != code:
            continue
        out.append(f)
    return out


def base_system(**over):
    """一套全部合规的木质干式系统，可用关键字覆盖任意列。"""
    row = {
        "系统编号": "S1", "粉尘类别": "木质", "服务建筑": "厂房甲",
        "服务防火分区": "甲区", "共用介质": "", "互联系统": "",
        "除尘方式": "干式", "压力方式": "负压", "控爆措施": "泄爆",
        "抑爆剂": "", "氧含量监测": "", "锁气卸灰": "是", "火花探测消除": "是",
        "风压差监测": "是", "前端工艺": "输送", "除杂装置": "是",
        "重力沉降室": "否", "巷道式风道": "否", "20区电气防爆": "是",
        "液位流速报警联锁": "", "失效设施": "",
    }
    row.update(over)
    return row


def base_place(**over):
    row = {
        "场所": "P1", "建筑结构": "单层", "场所内人员聚集": "",
        "遇湿自燃金属粉尘": "", "防氢积聚通风": "", "防水防潮": "",
        "清理制度": "是", "制度张贴": "是", "统计天数": "", "漏清理班次": "",
        "积尘严重": "否", "警示标志": "是",
    }
    row.update(over)
    return row


def run_systems(*rows):
    return m.analyze(list(rows), [])


def run_places(*rows):
    return m.analyze([], list(rows))


class TestParsing(unittest.TestCase):
    def test_parse_bool_true(self):
        for v in ("是", "有", "Y", "y", "yes", "YES", "1", "true", "True"):
            self.assertIs(m.parse_bool(v), True, v)

    def test_parse_bool_false(self):
        for v in ("否", "无", "N", "n", "no", "NO", "0", "false"):
            self.assertIs(m.parse_bool(v), False, v)

    def test_parse_bool_unknown(self):
        for v in (None, "", "  ", "不清楚", "未知", "乱写的"):
            self.assertIsNone(m.parse_bool(v), repr(v))

    def test_split_multi_both_semicolons(self):
        self.assertEqual(m.split_multi("甲;乙；丙"), ["甲", "乙", "丙"])
        self.assertEqual(m.split_multi(""), [])
        self.assertEqual(m.split_multi(None), [])
        self.assertEqual(m.split_multi("甲;; 乙 ;"), ["甲", "乙"])

    def test_read_csv_bom_and_chinese_semicolon(self):
        text = "﻿" + "系统编号,粉尘类别\nS1,木质；粮食饲料\n"
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False,
                                         encoding="utf-8") as f:
            f.write(text)
            path = f.name
        try:
            rows = m.read_csv_rows(path, "系统编号", "台账")
            self.assertEqual(rows[0]["系统编号"], "S1")
            self.assertEqual(m.split_multi(rows[0]["粉尘类别"]), ["木质", "粮食饲料"])
        finally:
            os.unlink(path)


class TestRuleD111(unittest.TestCase):
    def test_major_multistorey_non_frame(self):
        f = codes_of(run_places(base_place(建筑结构="多层非框架")), "D11-1")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["level"], m.MAJOR)

    def test_major_people_gathering(self):
        f = codes_of(run_places(base_place(场所内人员聚集="办公室；休息室")), "D11-1")
        self.assertEqual(len(f), 1)
        self.assertIn("办公室、休息室", f[0]["message"])

    def test_no_finding_clean_place(self):
        self.assertEqual(run_places(base_place()), [])


class TestRuleD112(unittest.TestCase):
    def test_major_multi_dust(self):
        f = codes_of(run_systems(base_system(粉尘类别="木质；铝镁金属")), "D11-2")
        self.assertEqual(len(f), 1)
        self.assertIn("不同类别", f[0]["message"])

    def test_major_shared_medium(self):
        f = codes_of(run_systems(base_system(共用介质="可燃气体")), "D11-2")
        self.assertEqual(len(f), 1)
        self.assertIn("可燃气体", f[0]["message"])

    def test_major_multi_building_and_zone(self):
        f = codes_of(run_systems(base_system(服务建筑="厂房甲;厂房乙",
                                              服务防火分区="一区;二区")), "D11-2")
        self.assertIn("建筑", f[0]["message"])
        self.assertIn("防火分区", f[0]["message"])

    def test_interconnect_bidirectional(self):
        rows = [base_system(系统编号="A", 互联系统="B"),
                base_system(系统编号="B")]
        fs = codes_of(run_systems(*rows), "D11-2")
        objs = sorted(f["object"] for f in fs)
        self.assertEqual(objs, ["A", "B"])
        self.assertTrue(all("互联互通" in f["message"] for f in fs))

    def test_interconnect_unknown_target_check(self):
        f = codes_of(run_systems(base_system(互联系统="不存在")) , "D11-2")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["level"], m.CHECK)

    def test_no_finding_single(self):
        self.assertEqual(codes_of(run_systems(base_system()), "D11-2"), [])


class TestRuleD113(unittest.TestCase):
    def test_major_dry_no_control(self):
        f = codes_of(run_systems(base_system(控爆措施="")), "D11-3")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["level"], m.MAJOR)

    def test_no_finding_with_explosion_venting(self):
        self.assertEqual(codes_of(run_systems(base_system(控爆措施="泄爆;抑爆")),
                                  "D11-3"), [])

    def test_window_only_note(self):
        f = codes_of(run_systems(base_system(控爆措施="观察窗")), "D11-3")[0]
        self.assertIn("观察窗不能代替泄爆", f["message"])

    def test_gebao_only_note_and_extra_finding(self):
        fs = run_systems(base_system(控爆措施="隔爆"))
        d3 = codes_of(fs, "D11-3")[0]
        self.assertIn("不得单独采取隔爆措施", d3["message"])
        note = codes_of(fs, "D11-3-NOTE")
        self.assertEqual(len(note), 1)
        self.assertEqual(note[0]["level"], m.NONCONF)

    def test_wet_not_applicable(self):
        self.assertEqual(codes_of(run_systems(base_system(除尘方式="湿式",
                                                           控爆措施="")),
                                  "D11-3"), [])


class TestInertSupp(unittest.TestCase):
    def test_inert_o2_check_when_missing(self):
        f = codes_of(run_systems(base_system(控爆措施="惰化")), "INERT-O2")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["level"], m.CHECK)
        self.assertIn("请补填", f[0]["message"])

    def test_inert_o2_ok(self):
        self.assertEqual(codes_of(run_systems(
            base_system(控爆措施="惰化", 氧含量监测="是")), "INERT-O2"), [])

    def test_supp_water_check(self):
        f = codes_of(run_systems(base_system(粉尘类别="铝镁金属", 控爆措施="抑爆",
                                              抑爆剂="水")), "SUPP-WATER")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["level"], m.CHECK)

    def test_supp_water_not_triggered_for_other_dust(self):
        self.assertEqual(codes_of(run_systems(
            base_system(控爆措施="抑爆", 抑爆剂="水")), "SUPP-WATER"), [])


class TestRuleD114(unittest.TestCase):
    def test_metal_positive_pressure_always_major(self):
        f = codes_of(run_systems(base_system(粉尘类别="铝镁金属", 压力方式="正压",
                                              火花探测消除="是")), "D11-4")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["level"], m.MAJOR)

    def test_other_dust_positive_no_spark_major(self):
        f = codes_of(run_systems(base_system(压力方式="正压", 火花探测消除="否")),
                     "D11-4")
        self.assertEqual(f[0]["level"], m.MAJOR)

    def test_other_dust_positive_spark_unknown_check(self):
        f = codes_of(run_systems(base_system(压力方式="正压", 火花探测消除="")),
                     "D11-4")
        self.assertEqual(f[0]["level"], m.CHECK)

    def test_negative_pressure_ok(self):
        self.assertEqual(codes_of(run_systems(base_system()), "D11-4"), [])


class TestRuleD115toD118(unittest.TestCase):
    def test_settling_chamber(self):
        f = codes_of(run_systems(base_system(重力沉降室="是")), "D11-5")
        self.assertEqual(len(f), 1)

    def test_lane_duct(self):
        f = codes_of(run_systems(base_system(巷道式风道="是")), "D11-5")
        self.assertEqual(len(f), 1)

    def test_lock_unload_metal_dry_major(self):
        f = codes_of(run_systems(base_system(粉尘类别="铝镁金属", 锁气卸灰="否")),
                     "D11-6")
        self.assertEqual(f[0]["level"], m.MAJOR)

    def test_lock_unload_unknown_check(self):
        f = codes_of(run_systems(base_system(锁气卸灰="")), "D11-6")
        self.assertEqual(f[0]["level"], m.CHECK)

    def test_lock_unload_wet_not_applicable(self):
        self.assertEqual(codes_of(run_systems(
            base_system(除尘方式="湿式", 锁气卸灰="")), "D11-6"), [])

    def test_elec20_major(self):
        f = codes_of(run_systems(base_system(**{"20区电气防爆": "否"})), "D11-7")
        self.assertEqual(f[0]["level"], m.MAJOR)

    def test_grind_without_remover_major(self):
        f = codes_of(run_systems(base_system(前端工艺="粉碎", 除杂装置="否")), "D11-8")
        self.assertEqual(len(f), 1)
        self.assertIn("杂物去除装置", f[0]["message"])

    def test_wood_sanding_without_spark_major(self):
        f = codes_of(run_systems(base_system(前端工艺="砂光", 火花探测消除="否")),
                     "D11-8")
        self.assertEqual(len(f), 1)
        self.assertIn("砂光机", f[0]["message"])

    def test_grind_and_sanding_two_findings(self):
        f = codes_of(run_systems(base_system(前端工艺="粉碎;砂光", 除杂装置="否",
                                              火花探测消除="否")), "D11-8")
        self.assertEqual(len(f), 2)


class TestRuleD14(unittest.TestCase):
    def test_one_finding_per_broken_device(self):
        f = codes_of(run_systems(base_system(失效设施="锁气卸灰;火花探测消除")), "D14")
        self.assertEqual(len(f), 2)
        self.assertTrue(all(x["level"] == m.MAJOR for x in f))
        self.assertIn("失效或者无效均判定为重大事故隐患", f[0]["message"])


class TestRuleR15(unittest.TestCase):
    def test_r15_wet_major_metal_no_interlock(self):
        f = codes_of(run_systems(base_system(除尘方式="湿式", 粉尘类别="铝镁金属",
                                              液位流速报警联锁="否")), "R15-WET")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["level"], m.NONCONF)

    def test_r15_wet_ok_with_interlock(self):
        self.assertEqual(codes_of(run_systems(
            base_system(除尘方式="湿式", 粉尘类别="铝镁金属",
                        液位流速报警联锁="是")), "R15-WET"), [])

    def test_r15_dry_check_when_not_major(self):
        # 淀粉不在 D11-6 适用范围内：锁气卸灰=否只出 R15-DRY CHECK
        f = codes_of(run_systems(base_system(粉尘类别="粮食饲料", 锁气卸灰="否",
                                              火花探测消除="否", 风压差监测="否")),
                     "R15-DRY")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["level"], m.CHECK)
        for name in ("锁气卸灰", "火花探测消除", "风压差监测"):
            self.assertIn(name, f[0]["message"])

    def test_r15_dry_suppressed_by_major(self):
        # 木质干式锁气卸灰=否已出 D11-6 MAJOR，同一设施不再出 R15-DRY
        fs = run_systems(base_system(锁气卸灰="否"))
        self.assertTrue(codes_of(fs, "D11-6", m.MAJOR))
        self.assertEqual(codes_of(fs, "R15-DRY"), [])

    def test_r15_dry_keeps_devices_not_covered(self):
        # 火花探测已被 D11-8 判重大，但风压差监测=否仍应提示
        fs = run_systems(base_system(前端工艺="砂光", 火花探测消除="否",
                                      风压差监测="否"))
        r = codes_of(fs, "R15-DRY")
        self.assertEqual(len(r), 1)
        self.assertIn("风压差监测", r[0]["message"])
        self.assertNotIn("火花探测消除", r[0]["message"])


class TestPlaceRules(unittest.TestCase):
    def test_d119_major_and_check(self):
        f = codes_of(run_places(base_place(遇湿自燃金属粉尘="是", 防氢积聚通风="否",
                                            防水防潮="")), "D11-9")
        levels = sorted(x["level"] for x in f)
        self.assertEqual(levels, [m.CHECK, m.MAJOR])

    def test_d119_not_triggered(self):
        self.assertEqual(codes_of(run_places(base_place(遇湿自燃金属粉尘="是",
                                                          防氢积聚通风="是",
                                                          防水防潮="是")),
                                  "D11-9"), [])

    def test_d1110_major(self):
        f = codes_of(run_places(base_place(积尘严重="是")), "D11-10")
        self.assertEqual(len(f), 1)

    def test_r18_sys(self):
        f = codes_of(run_places(base_place(清理制度="否", 制度张贴="否")), "R18-SYS")
        self.assertEqual(len(f), 2)
        self.assertTrue(all(x["level"] == m.NONCONF for x in f))

    def test_r18_shift_message(self):
        f = codes_of(run_places(base_place(统计天数="7", 漏清理班次="3")), "R18-SHIFT")
        self.assertEqual(len(f), 1)
        self.assertIn("统计 7 天漏 3 班", f[0]["message"])
        self.assertNotIn("第十项", f[0]["message"])

    def test_r18_shift_adds_item10_when_dusty(self):
        f = codes_of(run_places(base_place(漏清理班次="2", 积尘严重="是")), "R18-SHIFT")
        self.assertIn("已构成第十一条第十项", f[0]["message"])

    def test_r11_sign(self):
        f = codes_of(run_places(base_place(警示标志="否")), "R11-SIGN")
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["level"], m.NONCONF)


class TestQuotes(unittest.TestCase):
    """所有 finding 的 quote 必须是两份法规原文的子串。"""

    def test_all_quotes_are_substrings(self):
        sys_rows = [
            base_system(系统编号="A", 粉尘类别="木质；铝镁金属", 服务建筑="楼1;楼2",
                        服务防火分区="一区;二区", 共用介质="可燃蒸气", 互联系统="B",
                        控爆措施="观察窗", 压力方式="正压", 抑爆剂="水", 失效设施="锁气卸灰"),
            base_system(系统编号="B", 粉尘类别="碳素", 控爆措施="隔爆",
                        除尘方式="湿式", 液位流速报警联锁="否", 重力沉降室="是"),
        ]
        place_rows = [
            base_place(场所="X", 建筑结构="多层非框架", 场所内人员聚集="办公室",
                       遇湿自燃金属粉尘="是", 防氢积聚通风="否", 积尘严重="是",
                       清理制度="否", 制度张贴="否", 漏清理班次="1", 警示标志="否"),
        ]
        findings = m.analyze(sys_rows, place_rows)
        self.assertTrue(findings)
        for f in findings:
            q = f["quote"]
            self.assertTrue(q in LAW10_TEXT or q in LAW6_TEXT,
                            "quote 不是原文子串：%r" % q)

    def test_quote_by_code_complete(self):
        for code, _level, _desc in m.RULE_DESC:
            self.assertIn(code, m.QUOTE_BY_CODE)
            self.assertIn(code, m.CLAUSE_BY_CODE)
            self.assertIn(code, m.LEVEL_BY_CODE)


class TestInputErrors(unittest.TestCase):
    def _run(self, args):
        return subprocess.run([sys.executable, SCRIPT] + args,
                              capture_output=True)

    def test_exit_code_2_on_examples(self):
        r = self._run(["check", "--systems", os.path.join(EXAMPLES, "systems.csv"),
                       "--places", os.path.join(EXAMPLES, "places.csv")])
        self.assertEqual(r.returncode, 2)

    def test_exit_code_0_clean(self):
        with tempfile.TemporaryDirectory() as d:
            sp = os.path.join(d, "s.csv")
            pp = os.path.join(d, "p.csv")
            with io.open(sp, "w", encoding="utf-8") as f:
                f.write(",".join(m.SYSTEM_COLUMNS) + "\n")
                f.write(",".join(m.SYSTEM_COLUMNS and [
                    "S1", "木质", "厂房甲", "甲区", "", "", "干式", "负压", "泄爆",
                    "", "", "是", "是", "是", "输送", "是", "否", "否", "是", "", ""]) + "\n")
            with io.open(pp, "w", encoding="utf-8") as f:
                f.write(",".join(m.PLACE_COLUMNS) + "\n")
                f.write("P1,单层,,,是,是,是,是,10,0,否,是\n")
            r = self._run(["check", "--systems", sp, "--places", pp])
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))

    def test_exit_code_1_minor_only(self):
        with tempfile.TemporaryDirectory() as d:
            sp = os.path.join(d, "s.csv")
            with io.open(sp, "w", encoding="utf-8") as f:
                f.write(",".join(m.SYSTEM_COLUMNS) + "\n")
                f.write("S1,粮食饲料,厂房甲,甲区,,,干式,负压,泄爆,,,否,是,是,输送,"
                        "是,否,否,是,,\n")
            r = self._run(["check", "--systems", sp])
            self.assertEqual(r.returncode, 1)

    def test_exit_code_3_missing_file(self):
        r = self._run(["check", "--systems", "no_such_file.csv"])
        self.assertEqual(r.returncode, 3)
        self.assertNotEqual(r.stderr, b"")

    def test_exit_code_3_duplicate_id(self):
        with tempfile.TemporaryDirectory() as d:
            sp = os.path.join(d, "s.csv")
            header = ",".join(m.SYSTEM_COLUMNS)
            line = "S1,木质,厂房甲,甲区,,干式,负压,泄爆,,,是,是,是,输送,是,否,否,是,,"
            with io.open(sp, "w", encoding="utf-8") as f:
                f.write(header + "\n" + line + "\n" + line + "\n")
            r = self._run(["check", "--systems", sp])
            self.assertEqual(r.returncode, 3)
            self.assertIn("重复", r.stderr.decode("utf-8", "replace"))

    def test_exit_code_3_missing_required_column(self):
        with tempfile.TemporaryDirectory() as d:
            sp = os.path.join(d, "s.csv")
            with io.open(sp, "w", encoding="utf-8") as f:
                f.write("编号,粉尘类别\nS1,木质\n")
            r = self._run(["check", "--systems", sp])
            self.assertEqual(r.returncode, 3)


class TestCliOutputs(unittest.TestCase):
    def _run(self, args):
        return subprocess.run([sys.executable, SCRIPT] + args, capture_output=True)

    def test_json_output_parseable(self):
        r = self._run(["check", "--systems", os.path.join(EXAMPLES, "systems.csv"),
                       "--places", os.path.join(EXAMPLES, "places.csv"), "--json"])
        data = json.loads(r.stdout.decode("utf-8"))
        self.assertIn("summary", data)
        self.assertIn("findings", data)
        self.assertGreater(data["summary"]["major"], 0)
        self.assertEqual(data["summary"]["exit_code"], 2)
        self.assertEqual(data["summary"]["major"] + data["summary"]["nonconf"]
                         + data["summary"]["check"], len(data["findings"]))

    def test_out_writes_report_and_findings(self):
        with tempfile.TemporaryDirectory() as d:
            r = self._run(["check", "--systems", os.path.join(EXAMPLES, "systems.csv"),
                           "--places", os.path.join(EXAMPLES, "places.csv"),
                           "--out", d])
            self.assertEqual(r.returncode, 2)
            with io.open(os.path.join(d, "report.md"), encoding="utf-8") as fh:
                report = fh.read()
            self.assertIn("重大事故隐患清单", report)
            self.assertIn("不替代执法检查和专业评估", report)
            with open(os.path.join(d, "findings.csv"), "rb") as fh:
                raw = fh.read()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))  # utf-8-sig BOM
            with io.open(os.path.join(d, "findings.csv"), encoding="utf-8-sig") as fh:
                rows = list(m.csv.DictReader(fh))
            self.assertTrue(rows)
            self.assertEqual(list(rows[0].keys()), m.FINDING_COLUMNS)

    def test_template_command(self):
        with tempfile.TemporaryDirectory() as d:
            r = self._run(["template", "--out", d])
            self.assertEqual(r.returncode, 0)
            for name, cols in (("systems.csv", m.SYSTEM_COLUMNS),
                               ("places.csv", m.PLACE_COLUMNS)):
                path = os.path.join(d, name)
                self.assertTrue(os.path.isfile(path))
                with io.open(path, encoding="utf-8-sig") as f:
                    header = next(m.csv.reader(f))
                self.assertEqual(header, cols)

    def test_rules_and_cases_commands(self):
        r = self._run(["rules"])
        self.assertEqual(r.returncode, 0)
        text = r.stdout.decode("utf-8")
        for code, _lvl, _d in m.RULE_DESC:
            self.assertIn(code, text)
        r = self._run(["cases"])
        self.assertEqual(r.returncode, 0)
        text = r.stdout.decode("utf-8")
        for c in m.CASES:
            self.assertIn(c["来源"], text)
            self.assertIn(c["处罚"], text)


if __name__ == "__main__":
    unittest.main()