#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dust-ex-check：粉尘涉爆除尘系统台账批量体检工具（只用 Python 3.8+ 标准库）。

把“除尘系统台账”和“粉尘爆炸危险场所台账”两张 CSV 喂进来，逐套、逐场所对照：
  - 《工贸企业重大事故隐患判定标准》（应急管理部令第10号）第十一条、第十四条
  - 《工贸企业粉尘防爆安全规定》（应急管理部令第6号）第十四～十八条
挑出“重大事故隐患 / 不符合规定 / 请核对”三档问题，每条带条款号和原文片段。

子命令：
  check     体检两张台账 CSV
  template  生成空白 CSV 模板
  rules     打印规则码、档次、条款号表
  cases     打印内置典型案例表

退出码：0 全部通过；1 只有不符合/请核对；2 存在重大事故隐患；3 输入错误。

本工具只做台账文本比对，不替代执法检查和专业评估。
"""
import argparse
import csv
import io
import json
import os
import re
import sys

VERSION = "0.1.0"

MAJOR = "MAJOR"
NONCONF = "NONCONF"
CHECK = "CHECK"

LEVEL_ORDER = {MAJOR: 0, NONCONF: 1, CHECK: 2}
LEVEL_CN = {MAJOR: "重大事故隐患", NONCONF: "不符合规定", CHECK: "请核对"}

# ---------------------------------------------------------------------------
# 法规原文（照抄应急管理部令第10号第十一条、第十四条和第6号令第十四～十八条，
# 引文一律从这里截取，不许改写。）
# ---------------------------------------------------------------------------

LAW10_INTRO = "第十一条 存在粉尘爆炸危险的工贸企业有下列情形之一的，应当判定为重大事故隐患："

ITEM1 = "（一）粉尘爆炸危险场所设置在非框架结构的多层建(构)筑物内，或者粉尘爆炸危险场所内设有员工宿舍、会议室、办公室、休息室等人员聚集场所的；"
ITEM2 = "（二）不同类别的可燃性粉尘、可燃性粉尘与可燃气体等易加剧爆炸危险的介质共用一套除尘系统，或者不同建（构）筑物、不同防火分区共用一套除尘系统、除尘系统互联互通的；"
ITEM3 = "（三）干式除尘系统未采取泄爆、惰化、抑爆等任一种爆炸防控措施的；"
ITEM4 = "（四）铝镁等金属粉尘除尘系统采用正压除尘方式，或者其他可燃性粉尘除尘系统采用正压吹送粉尘时，未采取火花探测消除等防范点燃源措施的；"
ITEM5 = "（五）除尘系统采用重力沉降室除尘，或者采用干式巷道式构筑物作为除尘风道的；"
ITEM6 = "（六）铝镁等金属粉尘、木质粉尘的干式除尘系统未设置锁气卸灰装置的；"
ITEM7 = "（七）除尘器、收尘仓等划分为20区的粉尘爆炸危险场所电气设备不符合防爆要求的；"
ITEM8 = "（八）粉碎、研磨、造粒等易产生机械点燃源的工艺设备前，未设置铁、石等杂物去除装置，或者木制品加工企业与砂光机连接的风管未设置火花探测消除装置的；"
ITEM9 = "（九）遇湿自燃金属粉尘收集、堆放、储存场所未采取通风等防止氢气积聚措施，或者干式收集、堆放、储存场所未采取防水、防潮措施的；"
ITEM10 = "（十）未落实粉尘清理制度，造成作业现场积尘严重的。"

LAW10_ART14 = "第十四条 本标准所列情形中直接关系生产安全的监控、报警、防护等设施、设备、装置，应当保证正常运行、使用，失效或者无效均判定为重大事故隐患。"

CLAUSE10_ART11_1 = "判定标准第十一条第一项"
CLAUSE10_ART11_2 = "判定标准第十一条第二项"
CLAUSE10_ART11_3 = "判定标准第十一条第三项"
CLAUSE10_ART11_4 = "判定标准第十一条第四项"
CLAUSE10_ART11_5 = "判定标准第十一条第五项"
CLAUSE10_ART11_6 = "判定标准第十一条第六项"
CLAUSE10_ART11_7 = "判定标准第十一条第七项"
CLAUSE10_ART11_8 = "判定标准第十一条第八项"
CLAUSE10_ART11_9 = "判定标准第十一条第九项"
CLAUSE10_ART11_10 = "判定标准第十一条第十项"
CLAUSE10_ART14 = "判定标准第十四条"
CLAUSE6_ART15 = "第6号令第十五条"
CLAUSE6_ART15_P2 = "第6号令第十五条第二款"
CLAUSE6_ART18 = "第6号令第十八条"
CLAUSE6_ART11_P2 = "第6号令第十一条第二款"

SENT_R15_GEBLO = "存在粉尘爆炸危险的工艺设备应当采用泄爆、隔爆、惰化、抑爆、抗爆等一种或者多种控爆措施，但不得单独采取隔爆措施。"
SENT_R15_CHENJIANG = "禁止采用粉尘沉降室除尘或者采用巷道式构筑物作为除尘风道。"
SENT_R15_ZHENGYA = "铝镁等金属粉尘应当采用负压方式除尘，其他粉尘受工艺条件限制，采用正压方式吹送时，应当采取可靠的防范点燃源的措施。"
SENT_R15_DRY = "采用干式除尘系统的粉尘涉爆企业应当按照《粉尘防爆安全规程》等有关国家标准或者行业标准规定，结合工艺实际情况，安装使用锁气卸灰、火花探测熄灭、风压差监测等装置，以及相关安全设备的监测预警信息系统，加强对可能存在点燃源和粉尘云的粉尘爆炸危险场所的实时监控。"
SENT_R15_WET = "铝镁等金属粉尘湿式除尘系统应当安装与打磨抛光设备联锁的液位、流速监测报警装置，并保持作业场所和除尘器本体良好通风，防止氢气积聚，及时规范清理沉淀的粉尘泥浆。"
SENT_R18_SYS = "粉尘涉爆企业应当按照《粉尘防爆安全规程》等有关国家标准或者行业标准，制定并严格落实粉尘爆炸危险场所的粉尘清理制度，明确清理范围、清理周期、清理方式和责任人员，并在相关粉尘爆炸危险场所醒目位置张贴。"
SENT_R18_SHIFT = "粉尘作业区域应当保证每班清理。"
SENT_R11_SIGN = "粉尘涉爆企业应当在粉尘爆炸较大危险因素的工艺、场所、设施设备和岗位，设置安全警示标志。"

# 各规则码引用的原文片段（逐字摘自第10号令、第6号令原文）。
QUOTE_BY_CODE = {
    "D11-1": ITEM1,
    "D11-2": ITEM2,
    "D11-3": ITEM3,
    "D11-3-NOTE": SENT_R15_GEBLO,
    "INERT-O2": ITEM3,
    "SUPP-WATER": ITEM3,
    "D11-4": ITEM4,
    "D11-5": ITEM5,
    "D11-6": ITEM6,
    "D11-7": ITEM7,
    "D11-8": ITEM8,
    "D11-9": ITEM9,
    "D11-10": ITEM10,
    "D14": LAW10_ART14,
    "R15-WET": SENT_R15_WET,
    "R15-DRY": SENT_R15_DRY,
    "R18-SYS": SENT_R18_SYS,
    "R18-SHIFT": SENT_R18_SHIFT,
    "R11-SIGN": SENT_R11_SIGN,
}

CLAUSE_BY_CODE = {
    "D11-1": CLAUSE10_ART11_1,
    "D11-2": CLAUSE10_ART11_2,
    "D11-3": CLAUSE10_ART11_3,
    "D11-3-NOTE": CLAUSE6_ART15,
    "INERT-O2": CLAUSE10_ART11_3,
    "SUPP-WATER": CLAUSE10_ART11_3,
    "D11-4": CLAUSE10_ART11_4,
    "D11-5": CLAUSE10_ART11_5,
    "D11-6": CLAUSE10_ART11_6,
    "D11-7": CLAUSE10_ART11_7,
    "D11-8": CLAUSE10_ART11_8,
    "D11-9": CLAUSE10_ART11_9,
    "D11-10": CLAUSE10_ART11_10,
    "D14": CLAUSE10_ART14,
    "R15-WET": CLAUSE6_ART15_P2,
    "R15-DRY": CLAUSE6_ART15_P2,
    "R18-SYS": CLAUSE6_ART18,
    "R18-SHIFT": CLAUSE6_ART18,
    "R11-SIGN": CLAUSE6_ART11_P2,
}

LEVEL_BY_CODE = {
    "D11-1": MAJOR, "D11-2": MAJOR, "D11-3": MAJOR, "D11-3-NOTE": NONCONF,
    "INERT-O2": CHECK, "SUPP-WATER": CHECK,
    "D11-4": MAJOR, "D11-5": MAJOR, "D11-6": MAJOR, "D11-7": MAJOR,
    "D11-8": MAJOR, "D11-9": MAJOR, "D11-10": MAJOR, "D14": MAJOR,
    "R15-WET": NONCONF, "R15-DRY": CHECK,
    "R18-SYS": NONCONF, "R18-SHIFT": NONCONF, "R11-SIGN": NONCONF,
}

RULE_DESC = [
    ("D11-1", MAJOR, "场所建在多层非框架建筑内，或场所内设有办公室、休息室等人员聚集场所"),
    ("D11-2", MAJOR, "多类粉尘/共用可燃介质/多建筑/多防火分区/互联互通共用一套除尘系统"),
    ("D11-3", MAJOR, "干式除尘系统未采取泄爆、惰化、抑爆等任一种爆炸防控措施"),
    ("D11-3-NOTE", NONCONF, "只采取隔爆措施（不得单独采取隔爆）"),
    ("INERT-O2", CHECK, "惰化系统未见氧含量在线监测报警"),
    ("SUPP-WATER", CHECK, "铝镁金属粉尘用水作抑爆剂"),
    ("D11-4", MAJOR, "铝镁金属正压除尘，或其他粉尘正压吹送无火花探测消除"),
    ("D11-5", MAJOR, "采用重力沉降室除尘或干式巷道式构筑物作除尘风道"),
    ("D11-6", MAJOR, "铝镁/木质粉尘干式除尘系统未设置锁气卸灰装置"),
    ("D11-7", MAJOR, "20区粉尘爆炸危险场所电气设备不符合防爆要求"),
    ("D11-8", MAJOR, "粉碎/研磨/造粒前未设除杂装置；木制品砂光风管未设火花探测消除"),
    ("D11-9", MAJOR, "遇湿自燃金属粉尘场所无防氢积聚通风或无防水防潮措施"),
    ("D11-10", MAJOR, "未落实粉尘清理制度，作业现场积尘严重"),
    ("D14", MAJOR, "监控、报警、防护等安全设施失效或者无效"),
    ("R15-WET", NONCONF, "铝镁金属湿式除尘系统未装与打磨抛光设备联锁的液位、流速监测报警"),
    ("R15-DRY", CHECK, "干式系统缺少锁气卸灰、火花探测熄灭、风压差监测等装置（未被上文判重大的部分）"),
    ("R18-SYS", NONCONF, "粉尘清理制度未制定或未在醒目位置张贴"),
    ("R18-SHIFT", NONCONF, "统计期内有班次未清理粉尘"),
    ("R11-SIGN", NONCONF, "粉尘爆炸危险场所未设置警示标志"),
]

CASES = [
    {"时间": "2026-05", "地点": "内蒙古包头", "行业": "碳素",
     "问题": "5 个场所干式除尘系统未采取任一控爆措施",
     "判定": "第十一条第三项", "处罚": "公司 20.7 万元，生产负责人 0.5 万元",
     "来源": "https://www.sohu.com/a/1100729146_121106832"},
    {"时间": "2026-06-18", "地点": "河北石家庄藁城区", "行业": "饲料",
     "问题": "饲料仓库与加工车间两栋建筑共用一套除尘系统",
     "判定": "第十一条第二项", "处罚": "企业 1.5 万元，主要负责人 2.5 万元",
     "来源": "https://www.sohu.com/a/1094822590_121106842"},
    {"时间": "2026-06-11", "地点": "河北邢台", "行业": "家具",
     "问题": "板式车间内设办公室；推台锯电机非防爆",
     "判定": "第十一条第一项", "处罚": "合计 6.6 万元",
     "来源": "https://www.sohu.com/a/1094822590_121106842"},
    {"时间": "2025-04-18", "地点": "四川成都新都区", "行业": "家具",
     "问题": "正压吹送无火花探测消除；收尘仓用重力沉降室",
     "判定": "第十一条第四、五项", "处罚": "4.5 万元",
     "来源": "https://www.sohu.com/a/1100729146_121106832"},
    {"时间": "2025-04-01", "地点": "山东临沂", "行业": "木业",
     "问题": "锁气卸灰翻板被拆；砂光风管火花探测喷淋断水",
     "判定": "第十四条", "处罚": "4.5 万元",
     "来源": "https://www.sohu.com/a/1100729146_121106832"},
]

# ---------------------------------------------------------------------------
# 表头定义（template 命令与文档用）
# ---------------------------------------------------------------------------

SYSTEM_COLUMNS = ["系统编号", "粉尘类别", "服务建筑", "服务防火分区", "共用介质",
                  "互联系统", "除尘方式", "压力方式", "控爆措施", "抑爆剂",
                  "氧含量监测", "锁气卸灰", "火花探测消除", "风压差监测",
                  "前端工艺", "除杂装置", "重力沉降室", "巷道式风道",
                  "20区电气防爆", "液位流速报警联锁", "失效设施"]

PLACE_COLUMNS = ["场所", "建筑结构", "场所内人员聚集", "遇湿自燃金属粉尘",
                 "防氢积聚通风", "防水防潮", "清理制度", "制度张贴",
                 "统计天数", "漏清理班次", "积尘严重", "警示标志"]

_TRUE_WORDS = {"是", "有", "y", "yes", "1", "true"}
_FALSE_WORDS = {"否", "无", "n", "no", "0", "false"}
_UNKNOWN_WORDS = {"", "不清楚", "未知", "不详", "不确定"}


class InputError(Exception):
    """输入数据错误，对应退出码 3。"""


def parse_bool(value):
    """是/否字段解析：True / False / None（未知）。"""
    if value is None:
        return None
    v = str(value).strip().lower()
    if v in _UNKNOWN_WORDS:
        return None
    if v in _TRUE_WORDS:
        return True
    if v in _FALSE_WORDS:
        return False
    return None


def split_multi(value):
    """多值字段：中英文分号分隔，去空白、去空项、按原顺序去重。"""
    if value is None:
        return []
    parts = re.split(r"[;；]", str(value))
    seen = []
    for p in parts:
        p = p.strip()
        if p and p not in seen:
            seen.append(p)
    return seen


def parse_int(value):
    if value is None:
        return None
    v = str(value).strip()
    if re.fullmatch(r"\d+", v):
        return int(v)
    return None


def read_csv_rows(path, required_col, label):
    if not os.path.isfile(path):
        raise InputError("找不到%s文件：%s" % (label, path))
    try:
        with io.open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                raise InputError("%s文件为空：%s" % (label, path))
            names = [(n or "").strip() for n in reader.fieldnames]
            if required_col not in names:
                raise InputError("%s文件缺少必需列「%s」：%s" % (label, required_col, path))
            rows = []
            for raw in reader:
                row = {}
                for k, v in raw.items():
                    if k is None:
                        continue
                    row[k.strip()] = (v or "").strip()
                rows.append(row)
            return rows
    except UnicodeDecodeError as e:
        raise InputError("%s文件不是 UTF-8 编码：%s（%s）" % (label, path, e))


def col(row, name, default=""):
    v = row.get(name)
    return v if v is not None else default


def make_finding(level, code, obj, message, fix):
    return {
        "level": level,
        "code": code,
        "object": obj,
        "clause": CLAUSE_BY_CODE[code],
        "quote": QUOTE_BY_CODE[code],
        "message": message,
        "fix": fix,
    }


# ---------------------------------------------------------------------------
# 除尘系统台账检查
# ---------------------------------------------------------------------------

ALLOWED_CTRL = {"泄爆", "无焰泄爆", "惰化", "抑爆", "抗爆"}
MECH_PROCS = {"粉碎", "研磨", "造粒"}


def check_systems(rows):
    """rows: list[dict]（已读入的 systems 行）。返回 (findings, 出过 MAJOR 的设施)。"""
    findings = []
    ids = []
    for r in rows:
        sid = col(r, "系统编号")
        if not sid:
            raise InputError("除尘系统台账存在「系统编号」为空的行")
        ids.append(sid)
    dup = sorted(set(x for x in ids if ids.count(x) > 1))
    if dup:
        raise InputError("系统编号重复：%s" % "、".join(dup))
    known = set(ids)

    # 先算互联互通的成对关系（双向）
    link_partners = {}  # sid -> [对方编号]
    for r in rows:
        sid = col(r, "系统编号")
        partners = link_partners.setdefault(sid, [])
        for t in split_multi(col(r, "互联系统")):
            if t == sid:
                continue
            if t in known:
                if sid not in link_partners.get(t, []):
                    link_partners.setdefault(t, []).append(sid)
                if t not in partners:
                    partners.append(t)
            else:
                findings.append(make_finding(
                    CHECK, "D11-2", sid,
                    "互联系统栏写到的编号「%s」不在台账中，请核对互联互通情况" % t,
                    "核实互联互通对象，补全或删除该编号"))

    # 该系统下已被判为 MAJOR 的设施（供 R15-DRY 去重）
    major_facilities = {}  # sid -> set(设施名)

    def mark_major_facility(sid, facility):
        major_facilities.setdefault(sid, set()).add(facility)

    for r in rows:
        sid = col(r, "系统编号")
        dust = split_multi(col(r, "粉尘类别"))
        buildings = split_multi(col(r, "服务建筑"))
        zones = split_multi(col(r, "服务防火分区"))
        medium = col(r, "共用介质")
        mode = col(r, "除尘方式")
        pressure = col(r, "压力方式")
        ctrl = set(split_multi(col(r, "控爆措施")))
        supp_agent = col(r, "抑爆剂")
        o2 = parse_bool(col(r, "氧含量监测"))
        lock = parse_bool(col(r, "锁气卸灰"))
        spark = parse_bool(col(r, "火花探测消除"))
        dp = parse_bool(col(r, "风压差监测"))
        procs = set(split_multi(col(r, "前端工艺")))
        remover = parse_bool(col(r, "除杂装置"))
        settling = parse_bool(col(r, "重力沉降室"))
        duct = parse_bool(col(r, "巷道式风道"))
        elec20 = parse_bool(col(r, "20区电气防爆"))
        wetlink = parse_bool(col(r, "液位流速报警联锁"))
        broken = split_multi(col(r, "失效设施"))
        is_dry = mode == "干式"
        is_wet = mode == "湿式"
        has_metal = "铝镁金属" in dust
        has_wood = "木质" in dust

        # ---- D11-2 共用/互联 ----
        reasons = []
        if len(dust) > 1:
            reasons.append("粉尘类别包含 %d 类（%s），不同类别粉尘共用一套除尘系统"
                           % (len(dust), "、".join(dust)))
        if medium:
            reasons.append("与%s等易加剧爆炸危险的介质共用一套除尘系统" % medium)
        if len(buildings) > 1:
            reasons.append("服务 %d 个建筑（%s），不同建（构）筑物共用一套除尘系统"
                           % (len(buildings), "、".join(buildings)))
        if len(zones) > 1:
            reasons.append("服务 %d 个防火分区（%s），不同防火分区共用一套除尘系统"
                           % (len(zones), "、".join(zones)))
        if link_partners.get(sid):
            reasons.append("与系统 %s 互联互通" % "、".join(link_partners[sid]))
        if reasons:
            findings.append(make_finding(
                MAJOR, "D11-2", sid,
                "；".join(reasons),
                "按粉尘类别、建筑、防火分区拆分除尘系统，断开互联互通"))

        # ---- D11-3 / D11-3-NOTE 干式无控爆措施 ----
        if is_dry and not (ctrl & ALLOWED_CTRL):
            msg = "干式除尘系统未采取泄爆、惰化、抑爆等任一种爆炸防控措施"
            if ctrl == {"观察窗"}:
                msg += "（现有控爆措施仅“观察窗”；观察窗不能代替泄爆（应急管理部 2026-10 警示信息））"
            elif "隔爆" in ctrl:
                msg += "（现有控爆措施仅“隔爆”；第6号令第十五条：不得单独采取隔爆措施）"
            findings.append(make_finding(MAJOR, "D11-3", sid, msg,
                                         "增设泄爆、无焰泄爆、惰化、抑爆或抗爆措施"))
            if "隔爆" in ctrl:
                findings.append(make_finding(
                    NONCONF, "D11-3-NOTE", sid,
                    "只单独采取隔爆措施，不得单独采取隔爆",
                    "在隔爆之外增加一种或多种控爆措施"))

        # ---- INERT-O2 惰化无氧含量监测 ----
        if "惰化" in ctrl and o2 is not True:
            suffix = "" if o2 is False else "；台账未填写，请补填"
            findings.append(make_finding(
                CHECK, "INERT-O2", sid,
                "惰化系统未设氧含量在线监测报警，应急管理部 2026-10 警示信息列为"
                "第十一条第三项常见表现，请核对" + suffix,
                "惰化系统加装氧含量在线监测报警并纳入联锁"))

        # ---- SUPP-WATER 铝镁用水抑爆 ----
        if has_metal and "抑爆" in ctrl and "水" in supp_agent:
            findings.append(make_finding(
                CHECK, "SUPP-WATER", sid,
                "铝粉用水作抑爆剂被应急管理部警示信息列为常见问题，请核对抑爆剂选型",
                "核对抑爆剂选型，铝镁金属粉尘一般不用水基抑爆介质"))

        # ---- D11-4 正压 ----
        if pressure == "正压":
            if has_metal:
                findings.append(make_finding(
                    MAJOR, "D11-4", sid,
                    "铝镁等金属粉尘除尘系统采用正压除尘方式，本身即属重大事故隐患情形",
                    "铝镁等金属粉尘除尘系统改为负压方式"))
            elif spark is not True:
                if spark is False:
                    detail = "未采取火花探测消除"
                else:
                    detail = "台账未填写火花探测消除情况，请补填"
                findings.append(make_finding(
                    MAJOR if spark is False else CHECK, "D11-4", sid,
                    "其他可燃性粉尘除尘系统采用正压吹送粉尘时，%s" % detail,
                    "正压吹送系统加装火花探测消除装置，或将台账补填完整"))
                if spark is False:
                    mark_major_facility(sid, "火花探测消除")

        # ---- D11-5 重力沉降室 / 巷道式风道 ----
        if settling is True:
            findings.append(make_finding(
                MAJOR, "D11-5", sid, "除尘系统采用重力沉降室除尘",
                "取消重力沉降室，改为符合标准的干式或湿式除尘"))
        if duct is True:
            findings.append(make_finding(
                MAJOR, "D11-5", sid, "除尘系统采用干式巷道式构筑物作为除尘风道",
                "取消巷道式风道，改用符合标准的除尘风道"))

        # ---- D11-6 锁气卸灰 ----
        if is_dry and (has_metal or has_wood):
            if lock is False:
                findings.append(make_finding(
                    MAJOR, "D11-6", sid,
                    "铝镁/木质粉尘的干式除尘系统未设置锁气卸灰装置",
                    "加装锁气卸灰装置"))
                mark_major_facility(sid, "锁气卸灰")
            elif lock is None:
                findings.append(make_finding(
                    CHECK, "D11-6", sid,
                    "干式除尘系统（铝镁/木质粉尘）锁气卸灰装置情况未填写，请补填",
                    "补填锁气卸灰装置装设情况"))

        # ---- D11-7 20区电气防爆 ----
        if elec20 is False:
            findings.append(make_finding(
                MAJOR, "D11-7", sid,
                "除尘器、收尘仓等20区粉尘爆炸危险场所电气设备不符合防爆要求",
                "20区内电气设备更换为符合防爆要求的防爆型"))
        elif elec20 is None:
            findings.append(make_finding(
                CHECK, "D11-7", sid,
                "20区电气防爆情况未填写，请补填",
                "补填20区电气设备防爆符合性"))

        # ---- D11-8 除杂 / 木制品砂光火花探测 ----
        mech_hit = procs & MECH_PROCS
        if mech_hit and remover is not True:
            if remover is False:
                findings.append(make_finding(
                    MAJOR, "D11-8", sid,
                    "%s等易产生机械点燃源的工艺设备前未设置铁、石等杂物去除装置"
                    % "、".join(sorted(mech_hit)),
                    "在相应工艺设备前加装除杂（磁选、风选等）装置"))
            else:
                findings.append(make_finding(
                    CHECK, "D11-8", sid,
                    "%s工艺对应的除杂装置装设情况未填写，请补填" % "、".join(sorted(mech_hit)),
                    "补填除杂装置装设情况"))
        if has_wood and "砂光" in procs and spark is not True:
            if spark is False:
                findings.append(make_finding(
                    MAJOR, "D11-8", sid,
                    "木制品加工企业与砂光机连接的风管未设置火花探测消除装置",
                    "砂光机连接风管加装火花探测消除装置"))
                mark_major_facility(sid, "火花探测消除")
            else:
                findings.append(make_finding(
                    CHECK, "D11-8", sid,
                    "木制品砂光风管火花探测消除装置情况未填写，请补填",
                    "补填火花探测消除装置装设情况"))

        # ---- D14 失效设施 ----
        for name in broken:
            findings.append(make_finding(
                MAJOR, "D14", sid,
                "安全设施「%s」已失效或无效（失效或者无效均判定为重大事故隐患）" % name,
                "立即修复或更换「%s」，恢复正常运行并加强巡检记录" % name))

        # ---- R15-WET 铝镁湿式无联锁 ----
        if is_wet and has_metal and wetlink is False:
            findings.append(make_finding(
                NONCONF, "R15-WET", sid,
                "铝镁等金属粉尘湿式除尘系统未安装与打磨抛光设备联锁的液位、流速监测报警装置",
                "加装液位、流速监测报警装置并与打磨抛光设备联锁"))

        # ---- R15-DRY 干式监测装置缺失（未被上文判重大的设施）----
        missing = []
        for facility, val in (("锁气卸灰", lock), ("火花探测消除", spark),
                              ("风压差监测", dp)):
            if val is False and facility not in major_facilities.get(sid, set()):
                missing.append(facility)
        if is_dry and missing:
            findings.append(make_finding(
                CHECK, "R15-DRY", sid,
                "干式除尘系统%s情况为“否”，且未在其他条款判为重大事故隐患，"
                "请核对是否按工艺实际装设" % "、".join(missing),
                "结合工艺实际装设锁气卸灰、火花探测熄灭、风压差监测等装置"))

    return findings, major_facilities


# ---------------------------------------------------------------------------
# 粉尘爆炸危险场所台账检查
# ---------------------------------------------------------------------------

def check_places(rows):
    findings = []
    for r in rows:
        obj = col(r, "场所")
        if not obj:
            raise InputError("场所台账存在「场所」为空的行")
        struct = col(r, "建筑结构")
        people = split_multi(col(r, "场所内人员聚集"))
        wetself = parse_bool(col(r, "遇湿自燃金属粉尘"))
        h2vent = parse_bool(col(r, "防氢积聚通风"))
        waterproof = parse_bool(col(r, "防水防潮"))
        clean_rule = parse_bool(col(r, "清理制度"))
        posted = parse_bool(col(r, "制度张贴"))
        days = parse_int(col(r, "统计天数"))
        missed = parse_int(col(r, "漏清理班次"))
        dusty = parse_bool(col(r, "积尘严重"))
        sign = parse_bool(col(r, "警示标志"))

        # ---- D11-1 场所设置 ----
        if struct == "多层非框架":
            findings.append(make_finding(
                MAJOR, "D11-1", obj,
                "粉尘爆炸危险场所设置在非框架结构的多层建（构）筑物内",
                "迁出非框架多层建筑，或改造为符合要求的框架结构"))
        if people:
            findings.append(make_finding(
                MAJOR, "D11-1", obj,
                "粉尘爆炸危险场所内设有人员聚集场所：%s" % "、".join(people),
                "将人员聚集场所搬出粉尘爆炸危险场所"))

        # ---- D11-9 遇湿自燃金属粉尘 ----
        if wetself is True:
            for name, val, meas, fix in (
                    ("防氢积聚通风", h2vent, "通风等防止氢气积聚措施",
                     "加装防止氢气积聚的通风措施"),
                    ("防水防潮", waterproof, "防水、防潮措施",
                     "落实防水、防潮措施")):
                if val is False:
                    findings.append(make_finding(
                        MAJOR, "D11-9", obj,
                        "遇湿自燃金属粉尘收集、堆放、储存场所未采取%s" % meas,
                        fix))
                elif val is None:
                    findings.append(make_finding(
                        CHECK, "D11-9", obj,
                        "遇湿自燃金属粉尘场所「%s」情况未填写，请补填" % name,
                        "补填%s情况" % name))

        # ---- D11-10 积尘严重 ----
        if dusty is True:
            findings.append(make_finding(
                MAJOR, "D11-10", obj,
                "未落实粉尘清理制度，检查时现场积尘严重",
                "立即全面清理积尘，并落实每班清理制度"))

        # ---- R18-SYS 清理制度 ----
        if clean_rule is False:
            findings.append(make_finding(
                NONCONF, "R18-SYS", obj,
                "未制定粉尘清理制度（或未写明范围、周期、方式、责任人）",
                "制定粉尘清理制度，明确清理范围、周期、方式和责任人员"))
        if posted is False:
            findings.append(make_finding(
                NONCONF, "R18-SYS", obj,
                "粉尘清理制度未在场所醒目位置张贴",
                "在场所醒目位置张贴粉尘清理制度"))

        # ---- R18-SHIFT 漏清理班次 ----
        if missed is not None and missed > 0:
            span = ("统计 %s 天漏 %d 班" % (days, missed)) if days is not None \
                else ("统计期内漏 %d 班" % missed)
            msg = "第6号令第十八条：粉尘作业区域应当保证每班清理；%s" % span
            if dusty is True:
                msg += "；漏清且积尘严重，已构成第十一条第十项"
            findings.append(make_finding(
                NONCONF, "R18-SHIFT", obj, msg,
                "严格按班次清理粉尘并如实记录"))

        # ---- R11-SIGN 警示标志 ----
        if sign is False:
            findings.append(make_finding(
                NONCONF, "R11-SIGN", obj,
                "粉尘爆炸危险场所未设置安全警示标志",
                "在场所醒目位置设置安全警示标志"))

    return findings


# ---------------------------------------------------------------------------
# 汇总
# ---------------------------------------------------------------------------

def analyze(systems_rows, places_rows):
    findings = []
    if systems_rows:
        sys_findings, _ = check_systems(systems_rows)
        findings.extend(sys_findings)
    if places_rows:
        findings.extend(check_places(places_rows))
    findings.sort(key=lambda f: (LEVEL_ORDER[f["level"]], f["code"], f["object"]))
    return findings


def summarize(findings):
    n_major = sum(1 for f in findings if f["level"] == MAJOR)
    n_non = sum(1 for f in findings if f["level"] == NONCONF)
    n_chk = sum(1 for f in findings if f["level"] == CHECK)
    if n_major:
        code = 2
    elif n_non or n_chk:
        code = 1
    else:
        code = 0
    return {"major": n_major, "nonconf": n_non, "check": n_chk,
            "total": len(findings), "exit_code": code}


# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------

DISCLAIMER = "本报告由 dust-ex-check 按公开法规逐条比对生成，不替代执法检查和专业评估。"


def render_report(findings, summary, n_systems, n_places):
    lines = []
    lines.append("# 粉尘涉爆除尘系统台账体检报告")
    lines.append("")
    lines.append(DISCLAIMER)
    lines.append("")
    lines.append("- 生成工具：dust-ex-check v%s" % VERSION)
    lines.append("- 检查对象：除尘系统 %d 套，粉尘爆炸危险场所 %d 个" % (n_systems, n_places))
    lines.append("")
    lines.append("## 汇总")
    lines.append("")
    lines.append("| 档次 | 条数 |")
    lines.append("| --- | --- |")
    lines.append("| 重大事故隐患 | %d |" % summary["major"])
    lines.append("| 不符合规定 | %d |" % summary["nonconf"])
    lines.append("| 请核对 | %d |" % summary["check"])
    lines.append("")

    def section(title, level, group_by_object):
        sel = [f for f in findings if f["level"] == level]
        lines.append("## %s（%d 条）" % (title, len(sel)))
        lines.append("")
        if not sel:
            lines.append("无。")
            lines.append("")
            return
        if group_by_object:
            objects = []
            for f in sel:
                if f["object"] not in objects:
                    objects.append(f["object"])
            for obj in objects:
                lines.append("### %s" % obj)
                lines.append("")
                for f in sel:
                    if f["object"] != obj:
                        continue
                    lines.append("- **[%s] %s**（%s）" % (f["code"], f["message"], f["clause"]))
                    if f["quote"]:
                        lines.append("  - 原文：“%s”" % f["quote"])
                    lines.append("  - 整改：%s" % f["fix"])
                lines.append("")
        else:
            for f in sel:
                lines.append("- **%s｜%s**（%s）：%s" %
                             (f["object"], f["code"], f["clause"], f["message"]))
                if f["quote"]:
                    lines.append("  - 原文：“%s”" % f["quote"])
                lines.append("  - 整改：%s" % f["fix"])
            lines.append("")

    section("重大事故隐患清单", MAJOR, True)
    section("不符合规定清单", NONCONF, False)
    section("请核对清单", CHECK, False)

    lines.append("## 附：本次引用的条款原文")
    lines.append("")
    seen = []
    for f in findings:
        q = f["quote"]
        if q and q not in seen:
            seen.append(q)
    if not seen:
        lines.append("（本次未发现问题，无引用条款。）")
    for q in seen:
        lines.append("- %s" % q)
    lines.append("")
    return "\n".join(lines)


FINDING_COLUMNS = ["level", "code", "object", "clause", "quote", "message", "fix"]


def write_findings_csv(path, findings):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FINDING_COLUMNS)
        w.writeheader()
        for row in findings:
            w.writerow({k: row[k] for k in FINDING_COLUMNS})


def print_console(findings, summary, n_systems, n_places, out_dir=None):
    print("粉尘涉爆除尘系统台账体检（dust-ex-check v%s）" % VERSION)
    print("检查对象：除尘系统 %d 套，粉尘爆炸危险场所 %d 个" % (n_systems, n_places))
    print("汇总：重大事故隐患 %d 条，不符合规定 %d 条，请核对 %d 条"
          % (summary["major"], summary["nonconf"], summary["check"]))
    print(DISCLAIMER)
    print("")
    for f in findings:
        print("[%s] %s | %s | %s" % (LEVEL_CN[f["level"]], f["code"], f["object"], f["clause"]))
        print("    问题：%s" % f["message"])
        print("    整改：%s" % f["fix"])
    if out_dir:
        print("")
        print("已写出：%s" % os.path.join(out_dir, "report.md"))
        print("已写出：%s" % os.path.join(out_dir, "findings.csv"))
    print("")
    print("退出码：%d" % summary["exit_code"])


# ---------------------------------------------------------------------------
# 子命令
# ---------------------------------------------------------------------------

def cmd_check(args):
    try:
        systems_rows = read_csv_rows(args.systems, "系统编号", "除尘系统台账")
        places_rows = []
        if args.places:
            places_rows = read_csv_rows(args.places, "场所", "场所台账")
        findings = analyze(systems_rows, places_rows)
    except InputError as e:
        sys.stderr.write("输入错误：%s\n" % e)
        return 3
    summary = summarize(findings)
    out_dir = None
    if args.out:
        out_dir = args.out
        os.makedirs(out_dir, exist_ok=True)
        write_findings_csv(os.path.join(out_dir, "findings.csv"), findings)
        with io.open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as f:
            f.write(render_report(findings, summary, len(systems_rows), len(places_rows)))
    if args.json:
        payload = {"version": VERSION, "summary": summary, "findings": findings}
        sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    else:
        print_console(findings, summary, len(systems_rows), len(places_rows), out_dir)
    return summary["exit_code"]


def cmd_template(args):
    os.makedirs(args.out, exist_ok=True)
    for name, cols in (("systems.csv", SYSTEM_COLUMNS), ("places.csv", PLACE_COLUMNS)):
        path = os.path.join(args.out, name)
        with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerow(cols)
        print("已写出模板：%s" % path)
    return 0


def cmd_rules(args):
    print("%-12s %-8s %-24s %s" % ("规则码", "档次", "条款号", "内容"))
    for code, level, desc in RULE_DESC:
        print("%-12s %-8s %-24s %s" % (code, LEVEL_CN[level], CLAUSE_BY_CODE[code], desc))
    return 0


def cmd_cases(args):
    print("内置典型案例（来自公开处罚信息，仅作对照参考）：")
    print("")
    print("| 时间 | 地点 | 行业 | 问题 | 判定 | 处罚 | 来源 |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for c in CASES:
        print("| %s | %s | %s | %s | %s | %s | %s |" %
              (c["时间"], c["地点"], c["行业"], c["问题"], c["判定"], c["处罚"], c["来源"]))
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="dust_ex_check.py",
        description="粉尘涉爆除尘系统台账批量体检（应急管理部令第10号第十一条、第十四条，"
                    "第6号令第十四～十八条）")
    sub = p.add_subparsers(dest="cmd")

    pc = sub.add_parser("check", help="体检两张台账 CSV")
    pc.add_argument("--systems", required=True, help="除尘系统台账 CSV 路径")
    pc.add_argument("--places", help="粉尘爆炸危险场所台账 CSV 路径（可选）")
    pc.add_argument("--out", help="输出目录（写 report.md 和 findings.csv）")
    pc.add_argument("--json", action="store_true", help="stdout 只输出 JSON")
    pc.set_defaults(func=cmd_check)

    pt = sub.add_parser("template", help="生成空白 CSV 模板")
    pt.add_argument("--out", required=True, help="模板输出目录")
    pt.set_defaults(func=cmd_template)

    pr = sub.add_parser("rules", help="打印规则码、档次、条款号表")
    pr.set_defaults(func=cmd_rules)

    pcase = sub.add_parser("cases", help="打印内置典型案例表")
    pcase.set_defaults(func=cmd_cases)
    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "cmd", None):
        parser.print_help()
        return 3
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())