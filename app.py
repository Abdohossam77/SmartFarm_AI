
import os
import sqlite3
from datetime import date, datetime, timezone

import pycountry

from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_login import (
    LoginManager, UserMixin, login_user,
    login_required, logout_user, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

from database import initialize_database, DATABASE


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "local-development-key-only"
)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "سجل الدخول أولاً."
login_manager.login_message_category = "warning"

initialize_database()


# ==========================================
# Database
# ==========================================

def get_connection():
    connection = sqlite3.connect(str(DATABASE))
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    return connection


class User(UserMixin):
    def __init__(self, user_id, name, email, password_hash):
        self.id = str(user_id)
        self.name = name
        self.email = email
        self.password_hash = password_hash


@login_manager.user_loader
def load_user(user_id):
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()

        if not row:
            return None

        return User(
            row["id"], row["name"],
            row["email"], row["password_hash"]
        )
    finally:
        connection.close()



def get_default_farm(user_id, soil=None, area=None):
    connection = get_connection()

    try:
        farm = connection.execute(
            """SELECT id FROM farms
               WHERE user_id = ? AND farm_name = ?
               LIMIT 1""",
            (user_id, "My Farm")
        ).fetchone()

        if farm:
            farm_id = farm["id"]

            updates = []
            values = []

            if soil is not None:
                updates.append("soil_type = ?")
                values.append(soil)

            if area is not None:
                updates.append("area_feddan = ?")
                values.append(area)

            if updates:
                values.extend([farm_id, user_id])

                connection.execute(
                    f"""UPDATE farms
                        SET {", ".join(updates)}
                        WHERE id = ? AND user_id = ?""",
                    values
                )

        else:
            cursor = connection.execute(
                """INSERT INTO farms
                   (user_id, farm_name, area_feddan,
                    soil_type, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    user_id,
                    "My Farm",
                    area if area is not None else 1,
                    soil if soil is not None else "clay",
                    datetime.now(timezone.utc).isoformat()
                )
            )

            farm_id = cursor.lastrowid

        connection.commit()
        return farm_id

    finally:
        connection.close()

def get_default_farm(user_id, soil=None, area=None):
    connection = get_connection()
    try:
        farm = connection.execute(
        """SELECT id FROM farms
               WHERE user_id = ? AND farm_name = ?
               LIMIT 1""",
            (user_id, "My Farm")
        ).fetchone()

        if farm:
            farm_id = farm["id"]
            connection.execute(
                """UPDATE farms
                   SET soil_type = ?, area_feddan = ?
                   WHERE id = ? AND user_id = ?""",
                (soil, area, farm_id, user_id)
            )
        else:
            cursor = connection.execute(
                """INSERT INTO farms
                   (user_id, farm_name, area_feddan, soil_type, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    user_id, "My Farm", area, soil,
                    datetime.now(timezone.utc).isoformat()
                )
            )
            farm_id = cursor.lastrowid

        connection.commit()
        return farm_id
    finally:
        connection.close()


# ==========================================
# Global locations
# ==========================================

@app.route("/api/countries")
@login_required
def get_countries():
    countries = []

    for country in pycountry.countries:
        countries.append({
            "code": country.alpha_2,
            "name": country.name
        })

    countries.sort(key=lambda item: item["name"])

    return jsonify({"countries": countries})


@app.route("/api/subdivisions/<country_code>")
@login_required
def get_subdivisions(country_code):
    country_code = country_code.upper()

    if not pycountry.countries.get(alpha_2=country_code):
        return jsonify({"error": "رمز الدولة غير صحيح."}), 400

    subdivisions = pycountry.subdivisions.get(country_code=country_code)

    results = []

    if subdivisions:
        for subdivision in subdivisions:
            results.append({
                "code": subdivision.code,
                "name": subdivision.name,
                "type": subdivision.type
            })

    results.sort(key=lambda item: item["name"])

    return jsonify({
        "country_code": country_code,
        "subdivisions": results,
        "manual_entry": True
    })


# ==========================================
# Soil and water data
# ==========================================

SOIL_TYPES = {
    "clay": "التربة الطينية",
    "sandy": "التربة الرملية",
    "loam": "التربة الطميية",
    "calcareous": "التربة الجيرية",
    "saline": "التربة الملحية",
    "silty": "التربة السلتية"
}


WATER_TYPES = {
    "fresh": "مياه عذبة",
    "slightly_brackish": "مياه قليلة الملوحة",
    "brackish": "مياه متوسطة الملوحة",
    "saline": "مياه مالحة",
    "treated": "مياه معالجة",
    "rain": "مياه أمطار"
}


WATER_LEVELS = {
    "low": "مياه قليلة",
    "medium": "مياه متوسطة",
    "high": "مياه وفيرة"
}


# ==========================================
# Crops and varieties
# ==========================================

CROPS_DATABASE = [
    {
        "name": "Wheat",
        "name_ar": "القمح",
        "season": "winter",
        "soils": ["clay", "loam", "silty", "calcareous"],
        "water": ["low", "medium"],
        "water_need": "منخفض إلى متوسط",
        "description": "محصول حبوب مهم لإنتاج الدقيق.",
        "reason": "قد يناسب أنواعًا متعددة من الأراضي مع الصرف الجيد."
    },
    {
        "name": "Broad Beans",
        "name_ar": "الفول البلدي",
        "season": "winter",
        "soils": ["clay", "loam", "silty"],
        "water": ["medium"],
        "water_need": "متوسط",
        "description": "محصول بقولي مهم للاستهلاك الغذائي.",
        "reason": "يناسب الأراضي جيدة الصرف."
    },
    {
        "name": "Potatoes",
        "name_ar": "البطاطس",
        "season": "winter",
        "soils": ["sandy", "loam", "silty"],
        "water": ["medium", "high"],
        "water_need": "متوسط إلى مرتفع",
        "description": "محصول درني يستخدم في الغذاء والتصنيع.",
        "reason": "يفضل الأراضي المفككة جيدة الصرف."
    },
    {
        "name": "Barley",
        "name_ar": "الشعير",
        "season": "winter",
        "soils": ["sandy", "calcareous", "saline", "loam"],
        "water": ["low", "medium"],
        "water_need": "منخفض إلى متوسط",
        "description": "محصول حبوب يتحمل نقص المياه نسبيًا.",
        "reason": "يمكن أن يناسب بعض الظروف الصعبة."
    },
    {
        "name": "Clover",
        "name_ar": "البرسيم",
        "season": "winter",
        "soils": ["clay", "loam", "silty"],
        "water": ["medium", "high"],
        "water_need": "متوسط إلى مرتفع",
        "description": "محصول علفي مهم.",
        "reason": "يحتاج إلى إدارة مناسبة للري والصرف."
    },
    {
        "name": "Maize",
        "name_ar": "الذرة",
        "season": "summer",
        "soils": ["clay", "loam", "silty"],
        "water": ["medium", "high"],
        "water_need": "متوسط إلى مرتفع",
        "description": "محصول حبوب وعلف مهم.",
        "reason": "يحتاج إلى تربة مناسبة ومياه كافية."
    },
    {
        "name": "Rice",
        "name_ar": "الأرز",
        "season": "summer",
        "soils": ["clay", "silty"],
        "water": ["high"],
        "water_need": "مرتفع",
        "description": "محصول صيفي مرتفع الاحتياج للمياه.",
        "reason": "يتطلب ظروفًا مناسبة للاحتفاظ بالمياه."
    },
    {
        "name": "Cotton",
        "name_ar": "القطن",
        "season": "summer",
        "soils": ["clay", "loam", "silty"],
        "water": ["medium", "high"],
        "water_need": "متوسط إلى مرتفع",
        "description": "محصول اقتصادي لإنتاج الألياف.",
        "reason": "يحتاج إلى إدارة مناسبة للتربة والري."
    },
    {
        "name": "Peanuts",
        "name_ar": "الفول السوداني",
        "season": "summer",
        "soils": ["sandy", "loam"],
        "water": ["medium"],
        "water_need": "متوسط",
        "description": "محصول بقولي وزيتي.",
        "reason": "يفضل الأراضي الخفيفة جيدة الصرف."
    },
    {
        "name": "Sesame",
        "name_ar": "السمسم",
        "season": "summer",
        "soils": ["sandy", "loam", "calcareous"],
        "water": ["low", "medium"],
        "water_need": "منخفض إلى متوسط",
        "description": "محصول زيتي.",
        "reason": "قد يناسب الأراضي الخفيفة جيدة الصرف."
    },
    {
        "name": "Tomatoes",
        "name_ar": "الطماطم",
        "season": "both",
        "soils": ["sandy", "loam", "silty"],
        "water": ["medium", "high"],
        "water_need": "متوسط إلى مرتفع",
        "description": "محصول خضروات مهم.",
        "reason": "يحتاج إلى صرف جيد وري منتظم."
    },
    {
        "name": "Sunflower",
        "name_ar": "عباد الشمس",
        "season": "summer",
        "soils": ["loam", "sandy", "calcareous"],
        "water": ["low", "medium"],
        "water_need": "منخفض إلى متوسط",
        "description": "محصول زيتي.",
        "reason": "يمكن النظر في زراعته مع الصرف الجيد."
    }
]


# أصناف وأمثلة أولية.
# يجب مراجعة الأصناف المعتمدة محليًا حسب الدولة والموسم.

CROP_VARIETIES = {
    "Wheat": [
        {
            "name": "Giza 171",
            "countries": ["EG"],
            "soils": ["clay", "loam", "silty"],
            "water_types": ["fresh", "slightly_brackish"],
            "note": "مثال لصنف مرتبط بالتوصيات المصرية."
        },
        {
            "name": "Sids 14",
            "countries": ["EG"],
            "soils": ["clay", "loam"],
            "water_types": ["fresh"],
            "note": "يجب التأكد من ملاءمته للمنطقة وموسم الزراعة."
        }
    ],
    "Maize": [
        {
            "name": "Single Cross 10",
            "countries": ["EG"],
            "soils": ["clay", "loam"],
            "water_types": ["fresh"],
            "note": "مثال لصنف مصري؛ راجع التوصيات المحلية."
        },
        {
            "name": "Open-pollinated maize varieties",
            "countries": [],
            "soils": ["clay", "loam", "silty"],
            "water_types": ["fresh", "rain"],
            "note": "اسم عام وليس صنفًا تجاريًا محددًا."
        }
    ],
    "Rice": [
        {
            "name": "Giza 179",
            "countries": ["EG"],
            "soils": ["clay", "silty"],
            "water_types": ["fresh"],
            "note": "مثال لصنف مرتبط بالزراعة المصرية."
        },
        {
            "name": "Locally approved rice varieties",
            "countries": [],
            "soils": ["clay", "silty"],
            "water_types": ["fresh"],
            "note": "يجب تحديد الصنف المعتمد في بلدك."
        }
    ],
    "Tomatoes": [
        {
            "name": "Local hybrid tomato varieties",
            "countries": [],
            "soils": ["sandy", "loam", "silty"],
            "water_types": ["fresh", "treated"],
            "note": "اختيار الهجين يعتمد على المناخ ومقاومة الأمراض."
        }
    ],
    "Potatoes": [
        {
            "name": "Spunta",
            "countries": [],
            "soils": ["sandy", "loam"],
            "water_types": ["fresh"],
            "note": "يجب التأكد من ملاءمته للمنطقة وموسم الزراعة."
        },
        {
            "name": "Agria",
            "countries": [],
            "soils": ["sandy", "loam"],
            "water_types": ["fresh"],
            "note": "تختلف ملاءمته حسب الغرض والظروف المحلية."
        }
    ],
    "Barley": [
        {
            "name": "Locally adapted barley varieties",
            "countries": [],
            "soils": ["sandy", "loam", "calcareous", "saline"],
            "water_types": ["fresh", "slightly_brackish"],
            "note": "يجب تحديد الصنف حسب مستوى الملوحة والمناخ."
        }
    ],
    "Cotton": [
        {
            "name": "Locally approved cotton varieties",
            "countries": [],
            "soils": ["clay", "loam"],
            "water_types": ["fresh"],
            "note": "أصناف القطن تختلف بشدة حسب الدولة والمنطقة."
        }
    ],
    "Broad Beans": [
        {
            "name": "Locally adapted faba bean varieties",
            "countries": [],
            "soils": ["clay", "loam", "silty"],
            "water_types": ["fresh"],
            "note": "يجب مراجعة الأصناف الموصى بها محليًا."
        }
    ],
    "Clover": [
        {
            "name": "Local clover varieties",
            "countries": [],
            "soils": ["clay", "loam", "silty"],
            "water_types": ["fresh"],
            "note": "يختلف الاختيار حسب الغرض ومدة النمو."
        }
    ],
    "Peanuts": [
        {
            "name": "Local peanut varieties",
            "countries": [],
            "soils": ["sandy", "loam"],
            "water_types": ["fresh"],
            "note": "راجع الأصناف المعتمدة في منطقتك."
        }
    ],
    "Sesame": [
        {
            "name": "Local sesame varieties",
            "countries": [],
            "soils": ["sandy", "loam", "calcareous"],
            "water_types": ["fresh"],
            "note": "اختيار الصنف يتوقف على المناخ وموعد الزراعة."
        }
    ],
    "Sunflower": [
        {
            "name": "Local sunflower hybrids",
            "countries": [],
            "soils": ["loam", "sandy", "calcareous"],
            "water_types": ["fresh"],
            "note": "يجب مراجعة الهجن المعتمدة محليًا."
        }
    ]
}


def get_varieties(crop_name, soil, water_type, country_code):
    varieties = CROP_VARIETIES.get(crop_name, [])
    results = []

    for variety in varieties:
        if soil not in variety["soils"]:
            continue

        if water_type not in variety["water_types"]:
            continue

        allowed_countries = variety["countries"]

        if allowed_countries and country_code not in allowed_countries:
            continue

        results.append({
            "name": variety["name"],
            "note": variety["note"]
        })

    return results


# ==========================================
# Crop recommendation engine
# ==========================================

def recommend_crops(soil, season, water, water_type, country_code):
    results = []

    for crop in CROPS_DATABASE:
        if crop["season"] not in (season, "both"):
            continue

        score = 0
        reasons = []

        if soil in crop["soils"]:
            score += 40
            reasons.append("نوع التربة مناسب مبدئيًا.")
        else:
            score += 5
            reasons.append("تحتاج ملاءمة التربة إلى تحقق إضافي.")

        if water in crop["water"]:
            score += 20
            reasons.append("كمية المياه المتاحة مناسبة مبدئيًا.")
        else:
            score += 5
            reasons.append("قد تحتاج إلى إدارة دقيقة للمياه.")

        if crop["season"] == season:
            score += 20
            reasons.append("الموسم المختار يتوافق مع المحصول.")
        else:
            score += 10
            reasons.append("المحصول قد يزرع في أكثر من موسم حسب المنطقة.")

        if water_type == "fresh":
            score += 20
            reasons.append("نوع المياه عذب.")
        elif water_type == "rain":
            if water in ("low", "medium"):
                score += 15
                reasons.append("المياه من الأمطار؛ يجب مراعاة انتظام الهطول.")
            else:
                score += 5
        elif water_type == "treated":
            score += 10
            reasons.append("المياه المعالجة تحتاج إلى تحليل قبل استخدامها.")
        elif water_type == "slightly_brackish":
            score += 5
            reasons.append("يجب التحقق من تحمل المحصول للملوحة.")
        elif water_type == "brackish":
            score -= 5
            reasons.append("يلزم تحليل ملوحة المياه والتربة.")
        elif water_type == "saline":
            score -= 15
            reasons.append("المياه المالحة قد تحد من ملاءمة المحصول.")

        score = max(0, min(score, 100))

        if score >= 80:
            suitability = "ملاءمة مرتفعة مبدئيًا"
        elif score >= 55:
            suitability = "ملاءمة متوسطة مبدئيًا"
        else:
            suitability = "ملاءمة منخفضة مبدئيًا"

        varieties = get_varieties(
            crop["name"], soil, water_type, country_code
        )

        results.append({
            "name": crop["name"],
            "name_ar": crop["name_ar"],
            "score": score,
            "suitability": suitability,
            "description": crop["description"],
            "reason": crop["reason"],
            "matching_reasons": reasons,
            "water_need": crop["water_need"],
            "varieties": varieties
        })

    results.sort(key=lambda item: item["score"], reverse=True)

    for rank, crop in enumerate(results, start=1):
        crop["rank"] = rank

    return results


# ==========================================
# Soil analysis
# ==========================================

def analyze_soil_data(soil, ph_value, ec_value, drainage, location):
    findings = []
    recommendations = []

    soil_notes = {
        "clay": "التربة الطينية قد تحتفظ بالمياه لفترة أطول.",
        "sandy": "التربة الرملية سريعة الصرف وقد تفقد المياه والعناصر المتحركة بسرعة.",
        "loam": "التربة الطميية قد توفر توازنًا جيدًا بين الصرف والاحتفاظ بالمياه.",
        "calcareous": "التربة الجيرية قد تؤثر على إتاحة بعض العناصر.",
        "saline": "الأراضي الملحية تحتاج إلى تقييم الملوحة والصرف ومياه الري.",
        "silty": "التربة السلتية قد تحتفظ بالمياه وقد تتأثر بالانضغاط."
    }

    findings.append(soil_notes[soil])

    if ph_value is None:
        recommendations.append("أجرِ تحليل pH لعينة ممثلة من الحقل.")
    elif ph_value < 5.5:
        findings.append("قيمة pH تشير مبدئيًا إلى تربة حمضية.")
        recommendations.append("راجع تحليل المعمل قبل إضافة أي مادة لتعديل الحموضة.")
    elif ph_value <= 7.5:
        findings.append("قيمة pH قريبة تقريبًا من المجال المتعادل.")
    elif ph_value <= 8.5:
        findings.append("قيمة pH تشير مبدئيًا إلى تربة قلوية.")
        recommendations.append("اطلب تحليل العناصر المتاحة في التربة.")
    else:
        findings.append("قيمة pH تشير إلى قلوية مرتفعة.")
        recommendations.append("اطلب تحليلًا تفصيليًا قبل إضافة محسنات.")

    if ec_value is None:
        recommendations.append("اطلب قياس EC مع تحديد طريقة القياس.")
    else:
        findings.append("قيمة EC المدخلة: " + str(ec_value) + " dS/m.")
        findings.append(
            "تفسير EC يعتمد على طريقة القياس؛ لا تفترض أن القياس هو ECe "
            "إلا إذا أكد تقرير المعمل ذلك."
        )

    drainage_notes = {
        "good": "الصرف موصوف بأنه جيد.",
        "medium": "الصرف متوسط؛ تابع تجمع المياه بعد الري.",
        "poor": "الصرف الضعيف يحتاج إلى تقييم ميداني."
    }

    findings.append(drainage_notes[drainage])

    if drainage == "poor":
        recommendations.append("اطلب تقييمًا ميدانيًا للصرف ومنسوب الماء الأرضي.")
    elif drainage == "medium":
        recommendations.append("راقب تجمع المياه وسرعة اختفائها بعد الري.")

    if location:
        findings.append("الموقع المسجل: " + location)

    if not recommendations:
        recommendations.append(
            "تابع تحليل التربة ومياه الري وحدد برنامج الري والتسميد حسب المحصول."
        )

    return {
        "soil_name": SOIL_TYPES[soil],
        "findings": findings,
        "recommendations": recommendations,
        "notice": (
            "هذا فحص إرشادي أولي وليس بديلًا عن تحليل معمل التربة والمياه "
            "أو توصية مهندس زراعي محلي."
        )
    }


# ==========================================
# Authentication
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or len(password) < 8:
            flash("أدخل الاسم والبريد وكلمة مرور من 8 أحرف على الأقل.")
            return render_template("register.html")

        connection = get_connection()
        try:
            password_hash = generate_password_hash(password)

            connection.execute(
                """INSERT INTO users
                   (name, email, password_hash, created_at)
                   VALUES (?, ?, ?, ?)""",
                (
                    name, email, password_hash,
                    datetime.now(timezone.utc).isoformat()
                )
            )
            connection.commit()

            row = connection.execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()

            login_user(User(
                row["id"], row["name"],
                row["email"], row["password_hash"]
            ))

            return redirect(url_for("home"))

        except sqlite3.IntegrityError:
            flash("هذا البريد الإلكتروني مسجل بالفعل.")
        finally:
            connection.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        connection = get_connection()
        try:
            row = connection.execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()
        finally:
            connection.close()

        if row and check_password_hash(row["password_hash"], password):
            login_user(User(
                row["id"], row["name"],
                row["email"], row["password_hash"]
            ))
            return redirect(url_for("home"))

        flash("البريد الإلكتروني أو كلمة المرور غير صحيحة.")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


# ==========================================
# Home
# ==========================================

@app.route("/")
@login_required
def home():
    return render_template("index.html")


# ==========================================
# Crop recommendation endpoint
# ==========================================

@app.route("/recommend", methods=["POST"])
@login_required
def recommend():
    data = request.get_json(silent=True) or {}

    soil = data.get("soil", "clay")
    season = data.get("season", "winter")
    water = data.get("water", "medium")
    water_type = data.get("water_type", "fresh")

    country_code = str(data.get("country_code", "")).upper().strip()
    country = str(data.get("country", "")).strip()
    subdivision = str(data.get("subdivision", "")).strip()
    region = str(data.get("region", "")).strip()

    if soil not in SOIL_TYPES:
        return jsonify({"error": "نوع التربة غير صحيح."}), 400

    if season not in ("winter", "summer"):
        return jsonify({"error": "الموسم غير صحيح."}), 400

    if water not in WATER_LEVELS:
        return jsonify({"error": "كمية المياه غير صحيحة."}), 400

    if water_type not in WATER_TYPES:
        return jsonify({"error": "نوع المياه غير صحيح."}), 400

    if country_code and not pycountry.countries.get(alpha_2=country_code):
        return jsonify({"error": "الدولة المختارة غير صحيحة."}), 400

    if len(country) > 100 or len(subdivision) > 150 or len(region) > 150:
        return jsonify({"error": "بيانات الموقع أطول من المسموح."}), 400

    recommendations = recommend_crops(
        soil, season, water, water_type, country_code
    )

    location_parts = [
        part for part in [region, subdivision, country] if part
    ]
    location = "، ".join(location_parts)

    farm_id = get_default_farm(current_user.id, soil=soil)

    connection = get_connection()
    try:
        for crop in recommendations:
            connection.execute(
                """INSERT INTO crops
                   (farm_id, crop_name, season, planting_date, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    farm_id, crop["name"], season,
                    date.today().isoformat(),
                    datetime.now(timezone.utc).isoformat()
                )
            )
        connection.commit()
    finally:
        connection.close()

    return jsonify({
        "crops": [crop["name_ar"] for crop in recommendations],
        "recommendations": recommendations,
        "soil": soil,
        "soil_name": SOIL_TYPES[soil],
        "season": season,
        "season_name": (
            "الموسم الشتوي" if season == "winter" else "الموسم الصيفي"
        ),
        "water": water,
        "water_name": WATER_LEVELS[water],
        "water_type": water_type,
        "water_type_name": WATER_TYPES[water_type],
        "country": country,
        "country_code": country_code,
        "subdivision": subdivision,
        "region": region,
        "location": location,
        "notice": (
            "النتائج تقديرية. الأصناف المعروضة أمثلة أولية وليست قائمة "
            "شاملة بالأصناف المعتمدة في كل دولة. يجب مراجعة التوصيات "
            "الزراعية الرسمية في منطقتك وتحليل التربة والمياه."
        )
    })


# ==========================================
# Soil analysis endpoint
# ==========================================

@app.route("/analyze-soil", methods=["POST"])
@login_required
def analyze_soil():
    data = request.get_json(silent=True) or {}

    soil = data.get("soil", "")
    drainage = data.get("drainage", "")
    location = str(data.get("location", "")).strip()

    if soil not in SOIL_TYPES:
        return jsonify({"error": "اختر نوع تربة صحيحًا."}), 400

    if drainage not in ("good", "medium", "poor"):
        return jsonify({"error": "اختر حالة الصرف."}), 400

    def optional_number(value, field_name, minimum, maximum):
        if value is None or str(value).strip() == "":
            return None

        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError("قيمة " + field_name + " يجب أن تكون رقمًا.")

        if not minimum <= number <= maximum:
            raise ValueError("قيمة " + field_name + " خارج النطاق المقبول.")

        return number

    try:
        ph_value = optional_number(data.get("ph"), "pH", 0, 14)
        ec_value = optional_number(data.get("ec"), "EC", 0, 100)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    result = analyze_soil_data(
        soil, ph_value, ec_value, drainage, location
    )

    result.update({
        "soil": soil,
        "ph": ph_value,
        "ec": ec_value,
        "drainage": drainage,
        "location": location
    })

    return jsonify(result)


# ==========================================
# Irrigation calculator
# ==========================================

@app.route("/irrigation", methods=["POST"])
@login_required
def irrigation():
    data = request.get_json(silent=True) or {}

    try:
        area = float(data.get("area", 1))
        water_mm = float(data.get("water_mm", 10))

        if not (0 < area <= 100000) or not (0 <= water_mm <= 10000):
            return jsonify({
                "error": "أدخل مساحة وكمية مياه ضمن النطاق الصحيح."
            }), 400

    except (ValueError, TypeError):
        return jsonify({"error": "أدخل أرقامًا صحيحة."}), 400

    cubic_meters = area * water_mm * 4.2
    farm_id = get_default_farm(current_user.id, area=area)

    connection = get_connection()
    try:
        connection.execute(
            """INSERT INTO irrigation
               (farm_id, water_amount, irrigation_date, created_at)
               VALUES (?, ?, ?, ?)""",
            (
                farm_id, cubic_meters, date.today().isoformat(),
                datetime.now(timezone.utc).isoformat()
            )
        )
        connection.commit()
    finally:
        connection.close()

    return jsonify({
        "water_m3": round(cubic_meters, 2),
        "explanation": (
            "تقدير حسابي: 1 مم على فدان واحد يعادل تقريبًا 4.2 متر مكعب. "
            "الاحتياج الفعلي يتغير حسب المحصول ومرحلة النمو والتربة "
            "والطقس وكفاءة الري."
        )
    })


# ==========================================
# Agricultural assistant
# ==========================================

@app.route("/assistant", methods=["POST"])
@login_required
def assistant():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()

    if not question:
        answer = "اكتب سؤالك الزراعي أولاً."
    else:
        answer = (
            "استلمت سؤالك: " + question +
            "\nهذه نسخة أولية تجريبية. نحتاج معرفة المحصول ومرحلة النمو "
            "ونوع التربة ومصدر المياه قبل تقديم إرشاد مناسب."
        )

    return jsonify({"answer": answer})


# ==========================================
# Run
# ==========================================

if __name__ == "__main__":
    app.run(debug=True)
