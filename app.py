# -*- coding: utf-8 -*-
"""NU Honours 1st Year - Political Science (রাষ্ট্রবিজ্ঞান) রঙিন রেজাল্ট অ্যাপ।
চালানো:  pip install -r requirements.txt  &&  python app.py   ->  http://localhost:5000
টেস্ট (NU সাইট ছাড়া):  রোল 0000000 দিয়ে সার্চ করলে ডেমো রেজাল্ট আসবে।
"""
import re
import requests
from bs4 import BeautifulSoup
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__, static_folder="static")

# ===================== NU সাইটের সেটিং (HAR ফাইল থেকে যাচাই করা) =====================
NU_URL = "https://result.nu.ac.bd/"
NU_METHOD = "POST"
HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": NU_URL, "Origin": "https://result.nu.ac.bd"}
def build_payload(roll, reg, year):
    return {
        "csrf_token": "",
        "exm_code": "2201",        # Bachelor Degree (Honours) 1st Year
        "roll": roll,
        "reg": reg,
        "exm_year": year,
        "code": "",
        "submit": "Search Result",
    }
# ==================================================================================

# রাষ্ট্রবিজ্ঞান বিভাগ, অনার্স ১ম বর্ষ: কোড -> (ইংরেজি নাম, বাংলা নাম, পূর্ণমান)
SUBJECTS = {
    "8211571": ("History of Bangladesh: Language, Culture and Identity", "বাংলাদেশের ইতিহাস: ভাষা, সংস্কৃতি ও পরিচয়", 100),
    "8211951": ("Political Institutions and Organizations", "রাজনৈতিক প্রতিষ্ঠান ও সংগঠন", 100),
    "8211953": ("Ancient and Medieval Political Thought", "প্রাচীন ও মধ্যযুগীয় রাষ্ট্রচিন্তা", 100),
    "8211955": ("Government and Politics in South Asia", "দক্ষিণ এশিয়ার সরকার ও রাজনীতি", 100),
    "8211957": ("Introduction to Public Administration", "লোক প্রশাসন পরিচিতি", 100),
    "8212159": ("Introduction to Social Work", "সমাজকর্ম পরিচিতি", 100),
    "8216651": ("Information and Communication Technology (Theory)", "তথ্য ও যোগাযোগ প্রযুক্তি (তত্ত্বীয়)", 75),
    "8216652": ("ICT Lab", "আইসিটি ব্যবহারিক", 25),
}
# NU গ্রেডিং স্কেল: গ্রেড -> (গ্রেড পয়েন্ট, সর্বনিম্ন %, সর্বোচ্চ %)
SCALE = {"A+": (4.00, 80, 100), "A": (3.75, 75, 79), "A-": (3.50, 70, 74), "B+": (3.25, 65, 69),
         "B": (3.00, 60, 64), "B-": (2.75, 55, 59), "C+": (2.50, 50, 54), "C": (2.25, 45, 49),
         "D": (2.00, 40, 44), "F": (0.00, 0, 39)}


def parse_result(html):
    """NU রেজাল্ট পেজের HTML থেকে তথ্য বের করে।"""
    soup = BeautifulSoup(html, "html.parser")
    info, courses = {}, []
    for tr in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if len(cells) != 2:
            continue
        k, v = cells[0].strip(), cells[1].strip()
        if re.fullmatch(r"\d{7}", k):
            courses.append((k, v))
        elif k.lower() in ("name", "roll", "registration", "exam year", "result"):
            info[k.lower()] = v
    return info, courses


def build_response(info, courses):
    known = [c for c, _ in courses if c in SUBJECTS]
    if not courses or not known:
        return {"ok": False, "message": "এই অ্যাপ শুধু রাষ্ট্রবিজ্ঞান বিভাগের অনার্স ১ম বর্ষের জন্য। এই রোলের কোর্স কোড মেলেনি।"}
    out = []
    for code, grade in courses:
        en, bn, full = SUBJECTS.get(code, (code, "", 100))
        g = grade.strip()
        row = {"code": code, "en": en, "bn": bn, "grade": g, "full": full}
        if g in SCALE:
            gp, lo, hi = SCALE[g]
            row.update(gp=f"{gp:.2f}", marks=f"{round(lo*full/100)}–{round(hi*full/100)}", passed=g != "F")
        else:  # Absent, Withheld ইত্যাদি
            row.update(gp="—", marks="—", passed=False)
        out.append(row)
    return {"ok": True, "name": info.get("name", ""), "roll": info.get("roll", ""),
            "reg": info.get("registration", ""), "year": info.get("exam year", ""),
            "result": info.get("result", ""), "courses": out}


@app.route("/")
def home():
    return send_from_directory("static", "index.html")


@app.route("/api/result")
def api_result():
    roll = request.args.get("roll", "").strip()
    reg = request.args.get("reg", "").strip()
    year = request.args.get("year", "").strip()
    if not (roll.isdigit() and reg.isdigit() and year.isdigit() and len(year) == 4):
        return jsonify(ok=False, message="রোল, রেজিস্ট্রেশন ও সাল শুধু সংখ্যায় সঠিকভাবে লিখুন।")
    if roll == "0000000":  # ডেমো মোড
        demo = ["C+", "B-", "B-", "C+", "C+", "Absent", "D", "A+"]
        info = {"name": "DEMO STUDENT", "roll": roll, "registration": reg, "exam year": year, "result": "Conditional Promoted"}
        return jsonify(build_response(info, list(zip(SUBJECTS.keys(), demo))))
    try:
        payload = build_payload(roll, reg, year)
        if NU_METHOD == "POST":
            r = requests.post(NU_URL, data=payload, headers=HEADERS, timeout=20)
        else:
            r = requests.get(NU_URL, params=payload, headers=HEADERS, timeout=20)
        r.raise_for_status()
    except Exception:
        return jsonify(ok=False, message="NU-এর সাইট থেকে রেজাল্ট আনা যায়নি। একটু পরে আবার চেষ্টা করুন।")
    info, courses = parse_result(r.text)
    if not info:
        return jsonify(ok=False, message="রেজাল্ট পাওয়া যায়নি। রোল, রেজিস্ট্রেশন ও সাল ঠিক আছে কিনা দেখুন।")
    return jsonify(build_response(info, courses))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
