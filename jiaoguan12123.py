import requests
import json
import time
import datetime
import sys
import os
import base64
import threading
import webbrowser
import warnings
warnings.filterwarnings("ignore")
import urllib3
urllib3.disable_warnings()


SESSION = requests.Session()
BASE_URL = "https://sx.122.gov.cn"
GAB_URL = "https://gab.122.gov.cn"
COOKIE_FILE = "cookies_12123.txt"
QR_CODE_FILE = "qrcode_login.png"

# 全局变量
QR_CODE_TOKEN = None
QR_POLLING = True
QR_LOGIN_SUCCESS = False
QR_RESULT_URL = None


def print_color(msg, color="green", end="\n"):
    print(msg, end=end)


def save_cookies():
    cookies = SESSION.cookies.get_dict()
    if cookies:
        with open(COOKIE_FILE, "w", encoding="utf-8") as f:
            json.dump(cookies, f)


def load_cookies():
    try:
        with open(COOKIE_FILE, "r", encoding="utf-8") as f:
            cookies = json.load(f)
        SESSION.cookies.update(cookies)
        return True
    except (FileNotFoundError, json.JSONDecodeError):
        return False


def api_request(method_name, params=None):
    if params is None:
        params = {}
    url = f"{BASE_URL}/web/api"
    data = {
        "method": method_name,
        "params": json.dumps(params, ensure_ascii=False),
    }
    headers = {
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "x-request-from": "website",
        "Referer": f"{BASE_URL}/web/html/",
    }
    resp = SESSION.post(url, data=data, headers=headers)
    try:
        result = resp.json()
    except:
        return None
    if result.get("code") != "C100000":
        return None
    data_val = result.get("data")
    if isinstance(data_val, str):
        try:
            result["data"] = json.loads(data_val)
        except:
            pass
    return result


def api_request_raw(method_name, params=None):
    """返回原始 JSON，不检查 code，用于调试"""
    if params is None:
        params = {}
    url = f"{BASE_URL}/web/api"
    data = {
        "method": method_name,
        "params": json.dumps(params, ensure_ascii=False),
    }
    headers = {
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "X-Requested-With": "XMLHttpRequest",
        "x-request-from": "website",
        "Referer": f"{BASE_URL}/web/html/",
    }
    resp = SESSION.post(url, data=data, headers=headers)
    try:
        return resp.json()
    except:
        return None


def comm_ajax(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
        "Referer": "https://gab.122.gov.cn/m/login",
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "application/json, text/javascript, */*; q=0.01",
    }
    resp = SESSION.get(GAB_URL + url, headers=headers, timeout=15, verify=False)
    return resp.json()


def gen_qrcode_img():
    global QR_CODE_TOKEN
    SESSION.get("https://gab.122.gov.cn/m/login", headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }, timeout=15, verify=False)
    data = comm_ajax("/eapp/qrCode/loginQrCodeImg")
    if not data or "img" not in data:
        return False
    QR_CODE_TOKEN = data.get("token")
    img_data = base64.b64decode(data["img"])
    with open(QR_CODE_FILE, "wb") as f:
        f.write(img_data)
    return True


def qr_polling():
    global QR_POLLING, QR_LOGIN_SUCCESS, QR_RESULT_URL
    while QR_POLLING:
        try:
            data = comm_ajax(f"/eapp/qrCode/queryQRCode?token={QR_CODE_TOKEN}")
            code = data.get("code")
            if code == "200":
                QR_RESULT_URL = data.get("url", "")
                QR_LOGIN_SUCCESS = True
                QR_POLLING = False
                break
            elif code == "202":
                pass
            time.sleep(1.5)
        except:
            time.sleep(2)


def qr_login_flow():
    """二维码登录流程：生成二维码 → 轮询 → 获取 session，返回是否成功"""
    global QR_CODE_TOKEN, QR_POLLING, QR_LOGIN_SUCCESS, QR_RESULT_URL
    QR_CODE_TOKEN = None
    QR_POLLING = True
    QR_LOGIN_SUCCESS = False
    QR_RESULT_URL = None

    print_color("正在生成二维码...", "yellow")
    if not gen_qrcode_img():
        return False
    print_color("请用12123 APP扫码", "cyan")
    try:
        webbrowser.open(os.path.abspath(QR_CODE_FILE))
    except:
        pass
    print_color("等待扫码...", "yellow")
    poll_thread = threading.Thread(target=qr_polling, daemon=True)
    poll_thread.start()
    while QR_POLLING and not QR_LOGIN_SUCCESS:
        time.sleep(0.5)
    try:
        os.remove(QR_CODE_FILE)
    except:
        pass
    if not QR_LOGIN_SUCCESS or not QR_RESULT_URL:
        print_color("登录失败", "red")
        return False
    SESSION.get(QR_RESULT_URL, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://gab.122.gov.cn/m/login",
    }, timeout=15, verify=False)
    SESSION.get(f"{BASE_URL}/web/html/", headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    })
    test = api_request("/netdrv/apply/checkStart")
    if test:
        save_cookies()
        return True
    print_color("登录失败", "red")
    return False


def switch_account():
    """切换账号：清除 cookies → 重新扫码登录"""
    SESSION.cookies.clear()
    if os.path.exists(COOKIE_FILE):
        os.remove(COOKIE_FILE)
    return qr_login_flow()


def step1_login():
    if load_cookies():
        test = api_request("/netdrv/apply/checkStart")
        if test:
            return True
        SESSION.cookies.clear()
    return qr_login_flow()


def step2_check_start():
    result = api_request("/netdrv/apply/checkStart")
    if not result:
        return None
    data = result["data"]

    # 显示用户基本信息
    print_color("=" * 40, "cyan")
    print_color("  用户基本信息", "cyan")
    print_color("=" * 40, "cyan")

    # 用户详细信息在 netTrffDrvFlowVo 中
    flow = data.get("netTrffDrvFlowVo", {})

    xm = flow.get("xm", "")
    if xm:
        print_color(f"  姓名: {xm}", "green")

    sfzmhm = flow.get("sfzmhm", flow.get("sfzmhmmc", ""))
    if sfzmhm:
        print_color(f"  身份证: {sfzmhm}", "green")

    zjcxmc = flow.get("zjcxmc", "")
    if zjcxmc:
        print_color(f"  准驾车型: {zjcxmc}", "green")

    sjhm = flow.get("sjhm", flow.get("sjhmHidden", ""))
    if sjhm:
        print_color(f"  手机号: {sjhm}", "green")

    ywlxmc = flow.get("ywlxmc", "")
    if ywlxmc:
        print_color(f"  业务类型: {ywlxmc}", "green")

    fzjgStr = flow.get("fzjgStr", "")
    if fzjgStr:
        print_color(f"  发证机关: {fzjgStr}", "green")

    yxqz = flow.get("yxqz", "")
    if yxqz:
        print_color(f"  学习证明有效期至: {yxqz}", "green")

    # 提示信息
    tips = data.get("tips", "")
    if tips:
        print_color(f"  提示: {tips}", "yellow")

    print_color("=" * 40, "cyan")

    kskm_list = data.get("kskmCodesV2", [])
    if not kskm_list:
        return None
    print_color("选择你要预约的科目：", "cyan")
    km_map = {}
    for idx, km in enumerate(kskm_list):
        km_code = km["kskm"]
        km_name = km.get("kskmmc", f"科目{km_code}")
        can_apply = km.get("canApply", False)
        status = "✅" if can_apply else "❌"
        print_color(f"  [{idx + 1}] {km_name} {status}", "green" if can_apply else "red")
        kscx_list = [k["kscx"] for k in km.get("kscxs", [])]
        km_map[str(idx + 1)] = {
            "kskm": km_code,
            "kscx": kscx_list[0] if kscx_list else "C1",
            "name": km_name,
        }
    return km_map


def step3_choose_subject(km_map):
    while True:
        choice = input("输入编号: ").strip()
        if choice in km_map:
            selected = km_map[choice]
            check_result = api_request("/netdrv/apply/checkBaseInfo", {
                "kskm": selected["kskm"],
                "kscx": selected["kscx"],
            })
            if not check_result:
                print_color("暂不可预约", "yellow")
                continue
            return check_result["data"], selected
        print_color("无效", "red")


def step4_choose_exam_site(check_data):
    exam_sites = check_data.get("examsiteVos", [])
    if not exam_sites:
        return None
    max_cc = check_data.get("maxyycc", 5)
    ksfs = check_data.get("ksfs", "1")
    print_color(f"最多选 {max_cc} 场", "yellow")
    print_color("选择你要预约的考场：", "cyan")
    site_map = {}
    for idx, site in enumerate(exam_sites):
        kcmc = site.get("kcmc", "未知")
        kczt = site.get("kczt", "")
        status = "✅" if kczt == "A" else "❌"
        print_color(f"  [{idx + 1}] {kcmc} {status}", "green" if kczt == "A" else "red")
        site_map[str(idx + 1)] = site.get("ksdd", "")
    while True:
        choice = input("输入编号: ").strip()
        if choice in site_map:
            return site_map[choice], max_cc, ksfs
        print_color("无效", "red")


def step6_query_layout(start_date, end_date, ksddqy, ksfs, kskm):
    layouts = None
    for param_name in ["ksdd", "ksddqy", "ksdddm"]:
        params = {"startTime": start_date, "endTime": end_date, param_name: ksddqy, "kskm": kskm}
        raw = api_request_raw("/netdrv/apply/getLimitLayout", params)
        if raw and raw.get("code") == "C100000":
            data = raw.get("data")
            if isinstance(data, str):
                try:
                    data = json.loads(data)
                except:
                    pass
            if data:
                layouts = data if isinstance(data, list) else [data]
                break
    if not layouts:
        return None
    date_map = {}
    for day_data in layouts:
        date_str = day_data.get("ksrq", "未知")
        if not date_str or date_str == "未知":
            continue
        grids = day_data.get("grids", day_data.get("ksccList", []))
        if not grids:
            continue
        date_entries = []
        all_full = True
        for grid in grids:
            if not grid:
                continue
            kscc_name = grid.get("ksccMc", grid.get("ksccmc", "未知"))
            jhxh = grid.get("jhxh", "")
            kszc = grid.get("kscczt", grid.get("kszczt", ""))
            kkrs = int(grid.get("kkrs", 0))
            sqrs = int(grid.get("sqrs", 0))
            pm = grid.get("pm", grid.get("paiming", grid.get("pmxx", "")))
            has_spot = kszc == "2"
            if has_spot:
                all_full = False
            status_str = "✅" if has_spot else "❌"
            date_entries.append({
                "kscc_name": kscc_name,
                "jhxh": jhxh,
                "status_str": status_str,
                "kkrs": kkrs,
                "sqrs": sqrs,
                "pm": pm,
                "selected": False,
            })
        if date_entries and not all_full:
            date_map[date_str] = {
                "entries": date_entries,
            }
    return date_map if date_map else None


def gen_code(global_idx):
    return f"{global_idx + 1}"

def step7_select_sessions_with_back(date_map, max_cc, ksddqy, ksfs, selected_km):
    """选择场次，支持 b=返回上一步 和 中途切换模式"""
    date_keys = list(date_map.keys())
    all_entries = []
    global_idx = 0
    print_color("选择你要预约的场次（输入代号，如 11）：", "cyan")
    for d_idx, date_str in enumerate(date_keys):
        day_info = date_map[date_str]
        print_color(f"  {date_str}", "cyan")
        for cc_idx, entry in enumerate(day_info["entries"]):
            code = gen_code(global_idx)
            global_idx += 1
            sel = "▶" if entry.get("selected") else " "
            info = f"{entry['kscc_name']} {entry['status_str']} 预约{entry['sqrs']}/{entry['kkrs']}人"
            if entry.get("pm"):
                info += f" 排名{entry['pm']}"
            print_color(f"    {sel}[{code}] {info}",
                       "green" if entry.get("selected") else "yellow")
            all_entries.append({
                "code": code,
                "date": date_str,
                "kscc_name": entry["kscc_name"],
                "jhxh": entry["jhxh"],
                "status_str": entry["status_str"],
                "kkrs": entry["kkrs"],
                "sqrs": entry["sqrs"],
                "pm": entry["pm"],
                "selected": False,
            })
    print_color("c=确认  r=重置  b=返回", "yellow")
    while True:
        cmd = input("输入代号: ").strip().lower()
        if cmd == "c":
            selected = [e for e in all_entries if e.get("selected")]
            if not selected:
                print_color("至少选一场", "red")
                continue
            if len(selected) > max_cc:
                print_color(f"最多 {max_cc} 场", "red")
                continue
            print_color(f"已选 {len(selected)} 场", "green")
            return selected
        elif cmd == "r":
            for e in all_entries:
                e["selected"] = False
            print_color("已重置", "yellow")
            continue
        elif cmd == "b":
            return None  # 返回上一级
        elif cmd == "q":
            selected = [e for e in all_entries if e.get("selected")]
            if not selected:
                print_color("至少选一场", "red")
                continue
            if len(selected) > max_cc:
                print_color(f"最多 {max_cc} 场", "red")
                continue
            print_color(f"已选 {len(selected)} 场", "green")
            return selected
        else:
            matched = [e for e in all_entries if e["code"] == cmd]
            if not matched:
                continue
            entry = matched[0]
            if "❌" in entry["status_str"]:
                continue
            entry["selected"] = not entry["selected"]


def choose_mode_after_site(ksddqy, ksfs, max_cc, selected_km):
    """选择模式，支持返回重新选考场/科目"""
    while True:
        print_color("\n选择模式：", "cyan")
        print_color("  1=普通预约  2=抢预约模式  b=返回重选考场", "cyan")
        mode = input("选择: ").strip().lower()

        if mode == "b":
            return "back_to_site"

        if mode == "1":
            today = datetime.date.today()
            start_date = today.strftime("%Y-%m-%d")
            end_date = (today + datetime.timedelta(days=30)).strftime("%Y-%m-%d")
            date_map = step6_query_layout(start_date, end_date, ksddqy, ksfs, selected_km["kskm"])
            if not date_map:
                print_color("目前无可用场次", "yellow")
                print_color("输入任意键返回，或 g 进入抢预约模式", "yellow")
                ret = input("选择: ").strip().lower()
                if ret == "g":
                    continue  # 重新显示模式选择
                continue
            selected = step7_select_sessions_with_back(date_map, max_cc, ksddqy, ksfs, selected_km)
            if selected is None:
                # 用户按 b 返回
                continue
            step8_read_notify()
            confirm = input("确认提交？(y/n): ").strip().lower()
            if confirm != "y":
                continue
            step9_submit_apply(start_date, end_date, selected)
            return "done"

        elif mode == "2":
            raw = input("目标日期 (多个用逗号分隔，如 2026-08-05,2026-08-06): ").strip()
            targets = [d.strip() for d in raw.replace("，", ",").split(",")]
            valid = True
            for t in targets:
                try:
                    datetime.datetime.strptime(t, "%Y-%m-%d")
                except:
                    print_color(f"日期格式错误: {t}", "red")
                    valid = False
                    break
            if not valid:
                continue
            step8_read_notify()
            grab_mode(ksddqy, ksfs, selected_km["kskm"], targets)
            return "done"


def step8_read_notify():
    api_request("/netdrv/apply/readNotify")


def grab_mode(ksddqy, ksfs, kskm, target_dates):
    """抢预约模式：指定多个日期，按顺序抢最靠前的可用日期"""
    import shutil
    target_dates = sorted(target_dates)
    print_color("进入抢预约模式", "cyan")
    for d in target_dates:
        print_color(f"  目标: {d}", "yellow")
    print_color("每3秒更新一次数据，按 Ctrl+C 停止", "yellow")

    # 记录上一次的显示信息，用于判断数据是否有变化
    last_display = {}

    while True:
        try:
            for target_date in target_dates:
                date_map = step6_query_layout(target_date, target_date, ksddqy, ksfs, kskm)
                if not date_map or target_date not in date_map:
                    continue

                entries = date_map[target_date]["entries"]
                available = [e for e in entries if "✅" in e["status_str"] and e["sqrs"] < e["kkrs"]]

                # 如果有上次显示数据，先清理终端行（用 \r 回到行首覆盖）
                if available:
                    # 构建当前要显示的信息
                    display_lines = []
                    display_lines.append(f"  === {target_date} 实时数据 ===")
                    for e in available:
                        line = f"  [{e['kscc_name']}]  已预约 {e['sqrs']}/{e['kkrs']} 人"
                        if e.get("pm"):
                            line += f"  排名 {e['pm']}"
                        display_lines.append(line)

                    # 判断数据是否有变化（变色提示）
                    changed = False
                    for e in available:
                        key = e['jhxh']
                        prev = last_display.get(key)
                        cur = (e['sqrs'], e['kkrs'])
                        if prev is not None and prev != cur:
                            changed = True
                        last_display[key] = cur

                    # 移除上一轮多余的日期头
                    change_mark = " 🔄数据已更新" if changed else ""
                    print_color(display_lines[0] + change_mark, "green")
                    for line in display_lines[1:]:
                        print_color(line, "green" if not changed else "cyan")

                    # 检查是否有可用场次
                    available_count = len(available)
                    full_count = len(entries) - available_count
                    if full_count > 0:
                        print_color(f"  (已满 {full_count} 场，可抢 {available_count} 场)", "yellow")
                    print_color("")  # 空行
                else:
                    # 没有可用场次时显示已满信息
                    print_color(f"  {target_date}: ", "red", end="")
                    for e in entries:
                        print_color(f"{e['kscc_name']} {e['sqrs']}/{e['kkrs']}人  ", "red", end="")
                    print_color("  ❌", "red")
                    target_dates = [d for d in target_dates if d != target_date]
                    if not target_dates:
                        print_color("\n所有日期已检测完毕，退出", "yellow")
                        return False
                    continue

                # 检测到可用场次
                print_color(f"\n{target_date} 有可用场次！当前：", "green")
                for e in available:
                    print_color(f"  {e['kscc_name']} 预约{e['sqrs']}/{e['kkrs']}人", "green")

                print_color("请选择场次（输入编号，多个用空格，如 1 2）：", "cyan")
                for cc_idx, e in enumerate(available):
                    print_color(f"  [{cc_idx + 1}] {e['kscc_name']} 预约{e['sqrs']}/{e['kkrs']}人", "cyan")

                # 输入前先清掉最后一次轮询显示
                choice = input("输入编号: ").strip()
                if not choice:
                    # 清掉 terminal 上的输入提示行，继续轮询
                    continue

                selected = []
                for p in choice.split():
                    try:
                        idx = int(p) - 1
                        if 0 <= idx < len(available):
                            selected.append(available[idx])
                    except:
                        pass

                if not selected:
                    print_color("未选择有效场次", "red")
                    continue

                jhxhs = [s["jhxh"] for s in selected]
                jhxhs_str = "#".join(jhxhs)

                print_color("发送验证码...", "yellow")
                sms_result = api_request("/netdrv/apply/sendSms")
                if not sms_result:
                    print_color("验证码发送失败", "red")
                    continue

                yzm = input("验证码: ").strip()
                if not yzm:
                    continue

                print_color("提交中...", "yellow")
                submit_result = api_request("/netdrv/apply/saveApply", {
                    "startTime": target_date,
                    "endTime": target_date,
                    "yyfs": "1",
                    "jhxhs": jhxhs_str,
                    "yzm": yzm,
                })
                if submit_result:
                    print_color("=" * 45, "green")
                    print_color("  🎉 预约提交成功！", "green")
                    print_color("=" * 45, "green")
                    print_color("  提交时的场次数据：", "cyan")
                    for s in selected:
                        print_color(f"    {s['kscc_name']}: 预约 {s['sqrs']}/{s['kkrs']} 人", "cyan")
                    print_color("=" * 45, "green")

                    # 提交后立刻再查一次，获取最终数据
                    time.sleep(1)
                    final_map = step6_query_layout(target_date, target_date, ksddqy, ksfs, kskm)
                    if final_map and target_date in final_map:
                        final_entries = final_map[target_date]["entries"]
                        final_available = [e for e in final_entries if "✅" in e["status_str"] and e["sqrs"] < e["kkrs"]]
                        print_color("  提交后的最新数据：", "yellow")
                        for e in final_entries:
                            if e['jhxh'] in jhxhs:
                                print_color(f"    ✅ 你选的 {e['kscc_name']}: 预约 {e['sqrs']}/{e['kkrs']} 人", "green")
                            else:
                                print_color(f"    {e['kscc_name']}: 预约 {e['sqrs']}/{e['kkrs']} 人", "white")
                        print_color("=" * 45, "green")

                    print_color("结果请在12123 APP查看", "cyan")
                    return True
                print_color("预约失败", "red")

            if not target_dates:
                print_color("所有日期已检测完毕，退出", "yellow")
                return False

            time.sleep(3)
        except KeyboardInterrupt:
            print_color("\n已停止抢预约", "yellow")
            return False
        except:
            time.sleep(5)


def step9_submit_apply(start_date, end_date, selected):
    jhxhs_str = "#".join([s["jhxh"] for s in selected])
    dates = sorted(set([s["date"] for s in selected]))
    actual_start = dates[0]
    actual_end = dates[-1]
    print_color("发送验证码...", "yellow")
    sms_result = api_request("/netdrv/apply/sendSms")
    if not sms_result:
        return False
    yzm = input("验证码: ").strip()
    if not yzm:
        return False
    print_color("提交中...", "yellow")
    submit_result = api_request("/netdrv/apply/saveApply", {
        "startTime": actual_start,
        "endTime": actual_end,
        "yyfs": "1",
        "jhxhs": jhxhs_str,
        "yzm": yzm,
    })
    if submit_result:
        print_color("🎉 预约成功！", "green")
        print_color("结果请在12123 APP查看", "cyan")
        return True
    print_color("预约失败", "red")
    return False


def main():
    if not step1_login():
        sys.exit(1)

    print_color("1=开始预约  2=切换账号", "cyan")
    start = input("选择: ").strip()
    if start == "2":
        if switch_account():
            print_color("切换成功", "green")
            main()
        else:
            sys.exit(1)
        return

    km_map = step2_check_start()
    if not km_map:
        sys.exit(1)

    # 支持从选考场/选模式返回重选科目
    while True:
        check_data, selected_km = step3_choose_subject(km_map)
        site_result = step4_choose_exam_site(check_data)
        if not site_result:
            print_color("返回重选", "yellow")
            continue
        ksddqy, max_cc, ksfs = site_result

        result = choose_mode_after_site(ksddqy, ksfs, max_cc, selected_km)
        if result == "back_to_site":
            # 返回重选考场（即重新选科目后重新选考场）
            continue
        elif result == "done":
            break


if __name__ == "__main__":
    main()