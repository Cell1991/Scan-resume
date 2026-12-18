# เอกสารอธิบายโครงสร้างฐานข้อมูลระบบ iScan (`iscan_db`)

เอกสารฉบับนี้ออกแบบโครงสร้างฐานข้อมูล **MongoDB (`iscan_db`)** ให้สอดคล้องกับการใช้งานจริงระหว่าง **หน้าเว็บ (`apps/web-vue2`)** และ **หลังบ้าน (`apps/gateway` + `apps/api`)** 100% — ทุกตารางและทุกฟิลด์มีการใช้งานจริง ไม่มีส่วนเกินและไม่มีส่วนขาด คำนึงถึงความเร็วในการแสดงผล (แยกไฟล์ไบนารีออกจากตารางรายการ) และความเรียบง่ายในการดูแลรักษา

---

## 1. แผนภาพ Entity Relationship Diagram (ERD)

![iScan ERD](./images/fig5_erd_mongodb.png)

---

## 2. รายละเอียด Collections ทั้ง 6 ตาราง (MongoDB: `iscan_db`)

### 2.1 `job_categories` (หมวดหมู่ตำแหน่งงาน)
* **การใช้งานฝั่งหน้าบ้าน:** ใช้จัดกลุ่มรายการตำแหน่งงานในหน้า `CriteriaView.vue` และ `RolePicker.vue`

| ฟิลด์ | ชนิดข้อมูล | Key / Index | คำอธิบาย |
| :--- | :--- | :---: | :--- |
| `_id` | `ObjectId` | **PK** | รหัสหมวดหมู่งาน |
| `name` | `String` | **UK** | ชื่อหมวดหมู่ เช่น `"ไอทีและพัฒนาซอฟต์แวร์"` |
| `slug` | `String` | **UK** | รหัสอ้างอิง URL-friendly |
| `created_at` | `Date` | — | วันและเวลาที่สร้าง |

### 2.2 `job_criteria` (เกณฑ์ตำแหน่งงาน)
* **การใช้งานฝั่งหน้าบ้าน:** `CriteriaView.vue` และ `ScannerView.vue` (สร้าง/แก้ไข/ลบ/เลือกตำแหน่ง)

| ฟิลด์ | ชนิดข้อมูล | Key / Index | คำอธิบาย |
| :--- | :--- | :---: | :--- |
| `_id` | `ObjectId` | **PK** | รหัสเอกสารหลัก |
| `profile_id` | `String` | **UK / IDX** | รหัสโปรไฟล์ตำแหน่งงาน |
| `category_id` | `ObjectId` | **FK / IDX** | อ้างอิง `job_categories._id` |
| `job_title` | `String` | **IDX** | ชื่อตำแหน่งงาน |
| `min_experience_years` | `Number` | — | ประสบการณ์ขั้นต่ำ (ปี) |
| `created_at` / `updated_at` | `Date` | — | เวลาที่สร้าง / แก้ไขล่าสุด |

### 2.3 `job_skills` (ทักษะประจำตำแหน่งงาน)
* **การใช้งานฝั่งหน้าบ้าน:** จัดการรายการทักษะหลัก (`Must-Have`), ทักษะเสริม (`Hard Skills`), และ `Soft Skills` ใน `CriteriaView.vue`
* **ดัชนี:** Unique Compound Index `(criteria_id, skill_name, skill_type)`

| ฟิลด์ | ชนิดข้อมูล | Key / Index | คำอธิบาย |
| :--- | :--- | :---: | :--- |
| `_id` | `ObjectId` | **PK** | รหัสเอกสารหลัก |
| `criteria_id` | `ObjectId` | **UK / FK** | อ้างอิง `job_criteria._id` |
| `skill_name` | `String` | **UK / IDX** | ชื่อทักษะมาตรฐาน เช่น `Python`, `React`, `Communication` |
| `skill_type` | `String` | **UK** | ประเภททักษะ: `'hard'` หรือ `'soft'` |
| `is_must_have` | `Boolean` | — | `true` = ทักษะหลัก (น้ำหนัก 70%), `false` = ทักษะเสริม (30%) |

### 2.4 `candidates` (ข้อมูลผู้สมัคร)
* **การใช้งานฝั่งหน้าบ้าน:** แสดงชื่อ/อีเมล/เบอร์โทร และตรวจผู้สมัครซ้ำอัตโนมัติ (`POST /api/scans/check-duplicates`)

| ฟิลด์ | ชนิดข้อมูล | Key / Index | คำอธิบาย |
| :--- | :--- | :---: | :--- |
| `_id` | `ObjectId` | **PK** | รหัสผู้สมัคร |
| `full_name` | `String` | **IDX** | ชื่อ-นามสกุลผู้สมัคร |
| `email` | `String` | **UK / IDX** | อีเมลผู้สมัคร (Sparse Unique Index ใช้ตรวจประวัติซ้ำ) |
| `phone` | `String` | — | เบอร์โทรศัพท์ติดต่อ |
| `created_at` / `updated_at` | `Date` | — | เวลาที่สร้าง / อัปเดตข้อมูลติดต่อล่าสุด |

### 2.5 `resume_scans` (ประวัติการสแกนเรซูเม่แต่ละครั้ง)
* **การใช้งานฝั่งหน้าบ้าน:** ตารางประวัติใน `HistoryView.vue` (ค้นหา, กรองสถานะ, เรียงคะแนน, ปุ่ม "ตรวจแล้ว/ยังไม่ตรวจ", โน้ต, เปิดดูรายงาน)

| ฟิลด์ | ชนิดข้อมูล | Key / Index | คำอธิบาย |
| :--- | :--- | :---: | :--- |
| `_id` | `ObjectId` | **PK** | รหัสประวัติการสแกน |
| `candidate_id` | `ObjectId` | **FK / IDX** | อ้างอิง `candidates._id` |
| `criteria_id` | `ObjectId \| null` | **FK / IDX** | อ้างอิง `job_criteria._id` (`null` กรณีสแกนทั่วไป) |
| `filename` | `String` | — | ชื่อไฟล์เรซูเม่ต้นฉบับ |
| `score` | `Number` | — | คะแนนรวมความเหมาะสม (`0..100`) |
| `ats_passed` | `Boolean` | — | ผลการตรวจโครงสร้างเอกสาร ATS |
| `status` | `String` | **IDX** | `new`, `shortlisted`, `interview`, `rejected` |
| `reviewed` | `Boolean` | — | สถานะการตรวจสอบโดย HR (`ตรวจแล้ว` / `ยังไม่ตรวจ`) |
| `has_file` | `Boolean` | — | ระบุว่ามีไฟล์ต้นฉบับเก็บไว้ใน `resume_files` หรือไม่ |
| `notes` | `String` | — | โน้ตเพิ่มเติมจาก HR |
| `report` | `Object` | — | ผลวิเคราะห์ฉบับเต็ม (`ScanReport` Snapshot) |
| `created_at` / `updated_at` | `Date` | **IDX** | เวลาที่บันทึก / แก้ไขล่าสุด |

### 2.6 `resume_files` (ไฟล์เรซูเม่ต้นฉบับ)
* **การใช้งานฝั่งหน้าบ้าน:** ใช้เก็บไฟล์ PDF/DOCX/รูปภาพต้นฉบับแยกต่างหาก (`PUT/GET /api/scans/:id/file`) เพื่อไม่ให้การโหลดตารางประวัติใน `HistoryView.vue` ช้า

| ฟิลด์ | ชนิดข้อมูล | Key / Index | คำอธิบาย |
| :--- | :--- | :---: | :--- |
| `_id` | `ObjectId` | **PK** | รหัสไฟล์ |
| `scan_id` | `ObjectId` | **UK / FK** | อ้างอิง `resume_scans._id` (1 : 0..1) |
| `filename` | `String` | — | ชื่อไฟล์ต้นฉบับ (max 255) |
| `mime` | `String` | — | ชนิดไฟล์ (`application/pdf`, `image/png`, ฯลฯ) |
| `size` | `Number` | — | ขนาดไฟล์ (bytes) |
| `data` | `Buffer` | — | ข้อมูลไฟล์ไบนารี (สูงสุด `12MB`) |
| `created_at` / `updated_at` | `Date` | — | เวลาที่อัปโหลด / อัปเดต |

---

## 3. สรุปความสัมพันธ์ระหว่าง Collections

| ต้นทาง | ปลายทาง | ความสัมพันธ์ | คำอธิบาย |
| :--- | :--- | :---: | :--- |
| `job_categories` | `job_criteria` | **1 : 0..N** | 1 หมวดหมู่มีได้หลายตำแหน่งงาน (`category_id`) |
| `job_criteria` | `job_skills` | **1 : 0..N** | 1 ตำแหน่งงานมีได้หลายทักษะ (`criteria_id`) |
| `job_criteria` | `resume_scans` | **1 : 0..N** | 1 ตำแหน่งงานมีใบสแกนผู้สมัครได้หลายคน (`criteria_id`) |
| `candidates` | `resume_scans` | **1 : 0..N** | ผู้สมัคร 1 คนสแกนได้หลายครั้ง/หลายตำแหน่ง (`candidate_id`) |
| `resume_scans` | `resume_files` | **1 : 0..1** | การสแกน 1 ครั้งมีไฟล์ต้นฉบับแนบได้ไม่เกิน 1 ไฟล์ (`scan_id`) |
