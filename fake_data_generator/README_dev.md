# מערכת טלמטריה מתקדמת - מדריך הפעלה

מחולל נתוני טלמטריה בעל ביצועים גבוהים עם תמיכה בסכמה בינארית ומנגנון Fault Injection.

## התקנה מהירה

```bash
# התקנת החבילה
pip install -e .

# בדיקה שהמערכת עובדת
telegen --help
```

## תרחישי עומס - Load Profiles

### פרופילים מוכנים

הצגת כל הפרופילים הזמינים:
```bash
telegen profiles
```

#### פרופילי עומס בסיסיים:
- **low**: 100 rec/s, מתאים לפיתוח
- **medium**: 1,000 rec/s, מתאים לבדיקות אינטגרציה
- **high**: 10,000 rec/s, בדיקות ביצועים
- **stress**: 50,000 rec/s, בדיקות עומס מקסימליות

#### פרופילים מתקדמים:
- **burst**: עומס מתפרץ (100→5,000 rec/s במחזורים)
- **realistic**: דפוס משתנה הדומה למציאות
- **endurance**: בדיקת יציבות לטווח ארוך (24 שעות)

### הרצת תרחישי עומס

```bash
# עומס בסיסי לפיתוח
telegen generate --schema gpu_schema.json --load-profile low --duration 60

# עומס בינוני לבדיקות
telegen generate --schema gpu_schema.json --load-profile medium --duration 300

# עומס גבוה עם GPU
telegen generate --schema gpu_schema.json --load-profile high --gpu --duration 600

# בדיקת עומס קיצונית
telegen generate --schema gpu_schema.json --load-profile stress --workers 8 --duration 1800
```

### הגדרה מותאמת אישית

```bash
telegen generate \
  --schema gpu_schema.json \
  --rate 5000 \
  --batch-size 500 \
  --workers 6 \
  --duration 1200 \
  --rotate-size 1GB
```

## וולידציה והתאמה לסכמה

### בדיקה בסיסית

```bash
# וולידציה מהירה של הסכמה
telegen validate --schema gpu_schema.json

# בדיקה עם דוגמאות רשומות
telegen validate --schema gpu_schema.json --records 1000 --show-sample

# בדיקת עקביות גדלים
telegen validate --schema gpu_schema.json --records 5000 --check-size
```

### מידע מפורט על הסכמה

```bash
# הצגת פרטי הסכמה
telegen info gpu_schema.json

# פלט לדוגמה:
# Schema: gpu_telemetry_flat_v1
# Record size: 48 bytes
# Fields: 14
# Bit utilization: 352/384 (91.7%)
```

### בדיקת איכות הנתונים

```bash
# יצירה עם סטטיסטיקות מפורטות
telegen generate \
  --schema gpu_schema.json \
  --rate 1000 \
  --duration 10 \
  --verbose

# בדיקת פורמטים שונים
telegen generate --schema gpu_schema.json --format json --records 100
telegen generate --schema gpu_schema.json --format binary --records 100
telegen generate --schema gpu_schema.json --format influx --records 100
```

## מנגנון Fault Injection

### פרופילי שגיאות

```bash
# שגיאות קלות לפיתוח (2% שגיאות)
telegen generate --schema gpu_schema.json --fault-profile development --duration 60

# שגיאות מגוונות לבדיקות (5% שגיאות)
telegen generate --schema gpu_schema.json --fault-profile testing --duration 300

# שגיאות רבות לבדיקות עומס (15% שגיאות)
telegen generate --schema gpu_schema.json --fault-profile stress --duration 600
```

### שגיאות מותאמות אישית

```bash
# שיעור שגיאות ספציפי
telegen generate \
  --schema gpu_schema.json \
  --enable-faults \
  --fault-rate 0.08 \
  --duration 300

# סוגי שגיאות ספציפיים
telegen generate \
  --schema gpu_schema.json \
  --enable-faults \
  --fault-types out_of_range,wrong_type,missing_field \
  --fault-rate 0.05

# שמירת דוח שגיאות
telegen generate \
  --schema gpu_schema.json \
  --fault-profile testing \
  --save-fault-report faults_report.json \
  --duration 600
```

### יצירת הגדרות שגיאות

```bash
# רשימת סוגי השגיאות הזמינים
telegen list-fault-types

# יצירת קובץ הגדרות
telegen create-fault-config my_faults.json --profile testing

# הגדרות מותאמות אישית
telegen create-fault-config custom_faults.json \
  --fault-rate 0.1 \
  --include-types out_of_range,enum_invalid \
  --profile custom
```

### בדיקת מנגנון השגיאות

```bash
# בדיקה עם fault injection
telegen validate \
  --schema gpu_schema.json \
  --test-faults \
  --fault-rate 0.1 \
  --records 1000
```

## פורמטי פלט

```bash
# פורמט בינארי (ברירת מחדל - הכי מהיר וחסכוני)
telegen generate --schema gpu_schema.json --format binary

# JSON array
telegen generate --schema gpu_schema.json --format json

# NDJSON (שורה לכל רשומה)
telegen generate --schema gpu_schema.json --format ndjson

# InfluxDB Line Protocol
telegen generate --schema gpu_schema.json --format influx --measurement-name gpu_metrics

# דחיסה
telegen generate --schema gpu_schema.json --compress
```

## בדיקת ביצועים

### בנצ'מרק בסיסי
```bash
# השוואת מהירות יצירה
python -c "
from telemetry_system import create_generator
gen = create_generator(schema_file='gpu_schema.json')
results = gen.benchmark_generation_speed(test_records=10000)
print(f'Rate: {results[\"regular_records_per_sec\"]:.0f} records/sec')
"
```

### מדידת תפוקה
```bash
# בדיקת תפוקה עם פרופילים שונים
telegen generate --schema gpu_schema.json --load-profile low --duration 30 --verbose
telegen generate --schema gpu_schema.json --load-profile medium --duration 30 --verbose
telegen generate --schema gpu_schema.json --load-profile high --duration 30 --verbose
```

## פתרון בעיות נפוצות

### בדיקת תקינות הסכמה
```bash
# וודא שהסכמה תקינה
telegen info gpu_schema.json

# צפוי לראות:
# Format: binary
# Total bits: 384
# Record size: 48 bytes
# Bit utilization: >90%
```

### בדיקת נתונים שנוצרו
```bash
# בדוק קבצים שנוצרו
ls -la data/

# בדוק גודל קובץ (צריך להיות records × 48 bytes + overhead קטן)
du -h data/telemetry_*.bin
```

### בעיות ביצועים
```bash
# השתמש ב-GPU אם זמין
telegen generate --schema gpu_schema.json --gpu --rate 10000

# הגדל batch size לביצועים טובים יותר
telegen generate --schema gpu_schema.json --batch-size 1000

# הגדל מספר workers
telegen generate --schema gpu_schema.json --workers 8
```

### בעיות זיכרון
```bash
# הקטן את גודל rotation
telegen generate --schema gpu_schema.json --rotate-size 128MB

# השתמש בדחיסה
telegen generate --schema gpu_schema.json --compress

# הקטן batch size
telegen generate --schema gpu_schema.json --batch-size 50
```

## דוגמאות מהירות

### בדיקה יומית
```bash
# 10 דקות של נתונים בקצב בינוני
telegen generate --schema gpu_schema.json --load-profile medium --duration 600
```

### בדיקת לילה
```bash
# עומס יציבות למשך שעה
telegen generate --schema gpu_schema.json --load-profile realistic --duration 3600
```

### בדיקת עומס קיצונית
```bash
# בדיקת גבולות המערכת
telegen generate \
  --schema gpu_schema.json \
  --rate 100000 \
  --workers 16 \
  --gpu \
  --duration 1800 \
  --rotate-size 2GB \
  --compress
```

## קבצי תצורה

הדוגמה הבאה מציגה קובץ `types.json` אופציונלי:

```json
{
  "uint8": "np.uint8",
  "uint16": "np.uint16", 
  "uint32": "np.uint32",
  "uint64": "np.uint64",
  "int8": "np.int8",
  "float32": "np.float32",
  "bytes": "np.bytes_",
  "enum": "np.uint8"
}
```

המערכת תחפש אוטומטית קובץ `types.json` באותה תיקייה של הסכמה.
