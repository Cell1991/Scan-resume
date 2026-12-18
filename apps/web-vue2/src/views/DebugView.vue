<template>
  <div class="mx-auto px-4 px-sm-8 py-6" style="max-width: 1440px">
    <!-- Header & Security Notice -->
    <div class="d-flex flex-wrap align-center justify-space-between mb-5" style="gap: 12px">
      <div>
        <h1 class="text-h5 font-weight-bold" style="color: #181a20">
          Job Scoring AI — API Debug Console
        </h1>
        <p class="mb-0 mt-1" style="font-size: 15px; color: #4a4f5c">
          ทดสอบยิง API ทั้ง 7 endpoint เพื่อดู Request/Response จริงผ่าน Local Proxy (ไม่แตะไฟล์ <code>.env</code>)
        </p>
      </div>
      <div class="d-flex align-center" style="gap: 8px">
        <v-chip small color="#ecfdf3" text-color="#067647" class="font-weight-medium">
          <v-icon left small color="#067647">mdi-shield-lock-outline</v-icon>
          Zero-.env Mode (เก็บ Key เฉพาะใน Memory หน้าเว็บ)
        </v-chip>
      </div>
    </div>

    <!-- Environment & API Key Bar -->
    <v-card outlined class="mb-5 pa-4" style="border-radius: 12px; border-color: #e3e5ea; background: #ffffff">
      <v-row dense align="center">
        <v-col cols="12" md="5">
          <div class="mb-1 font-weight-medium" style="font-size: 14px; color: #343844">
            Environment (ล็อกเฉพาะ UAT)
          </div>
          <div class="d-flex align-center" style="gap: 8px">
            <v-chip small color="#eef1fb" text-color="#2347c8" class="font-weight-bold">
              UAT ONLY
            </v-chip>
            <span class="text-truncate" style="font-size: 13px; color: #4a4f5c; font-family: monospace">
              {{ baseUrl }}
            </span>
          </div>
        </v-col>

        <v-col cols="12" md="5">
          <div class="mb-1 font-weight-medium" style="font-size: 14px; color: #343844">
            apiKey Header (กรอกเองตอนทดสอบ)
          </div>
          <v-text-field
            v-model="apiKey"
            :type="showApiKey ? 'text' : 'password'"
            outlined
            dense
            hide-details
            placeholder="วาง apiKey ที่นี่ (ไม่ถูกบันทึกลงไฟล์หรือ .env)"
            :append-icon="showApiKey ? 'mdi-eye-off' : 'mdi-eye'"
            @click:append="showApiKey = !showApiKey"
          />
        </v-col>

        <v-col cols="12" md="2" class="d-flex justify-end">
          <v-btn
            outlined
            color="grey darken-1"
            small
            :disabled="!apiKey"
            @click="apiKey = ''"
          >
            ล้าง Key
          </v-btn>
        </v-col>
      </v-row>
    </v-card>

    <v-row>
      <!-- Left: Endpoint List -->
      <v-col cols="12" md="4" lg="3">
        <v-card outlined style="border-radius: 12px; border-color: #e3e5ea; background: #ffffff">
          <div class="px-4 py-3" style="border-bottom: 1px solid #e3e5ea">
            <div class="font-weight-bold" style="font-size: 15px; color: #181a20">
              Endpoints (7)
            </div>
          </div>
          <v-list dense nav class="pa-2">
            <v-list-item
              v-for="ep in endpoints"
              :key="ep.id"
              :class="{ 'debug-ep--active': selectedId === ep.id }"
              class="mb-1 rounded-lg"
              @click="selectEndpoint(ep.id)"
            >
              <v-list-item-content>
                <v-list-item-title class="font-weight-medium" style="font-size: 14px; color: #181a20">
                  {{ ep.title }}
                </v-list-item-title>
                <v-list-item-subtitle style="font-size: 12px; font-family: monospace; color: #4a4f5c">
                  POST {{ ep.pathTemplate }}
                </v-list-item-subtitle>
              </v-list-item-content>
              <v-list-item-action class="ml-1">
                <v-chip x-small outlined :color="ep.mode === 'multipart' ? 'deep-orange' : 'indigo'">
                  {{ ep.mode === "multipart" ? "FILE" : "JSON" }}
                </v-chip>
              </v-list-item-action>
            </v-list-item>
          </v-list>
        </v-card>

        <!-- Session Call History -->
        <v-card
          v-if="callHistory.length"
          outlined
          class="mt-4"
          style="border-radius: 12px; border-color: #e3e5ea; background: #ffffff"
        >
          <div class="px-4 py-3 d-flex align-center justify-space-between" style="border-bottom: 1px solid #e3e5ea">
            <span class="font-weight-bold" style="font-size: 14px; color: #181a20">ประวัติยิงในรอบนี้</span>
            <v-btn text x-small color="grey" @click="callHistory = []">ล้าง</v-btn>
          </div>
          <v-list dense class="pa-2" style="max-height: 260px; overflow-y: auto">
            <v-list-item
              v-for="(item, idx) in callHistory"
              :key="idx"
              class="rounded-lg mb-1"
              @click="restoreHistoryItem(item)"
            >
              <v-list-item-content>
                <v-list-item-title style="font-size: 13px; font-weight: 500">
                  {{ item.title }}
                </v-list-item-title>
                <v-list-item-subtitle style="font-size: 12px">
                  <span :style="{ color: item.ok ? '#067647' : '#b42318', fontWeight: 600 }">
                    {{ item.status }}
                  </span>
                  · {{ item.durationMs }} ms · {{ item.time }}
                </v-list-item-subtitle>
              </v-list-item-content>
            </v-list-item>
          </v-list>
        </v-card>
      </v-col>

      <!-- Right: Request Builder + Response Inspector -->
      <v-col cols="12" md="8" lg="9">
        <v-card outlined class="pa-5 mb-4" style="border-radius: 12px; border-color: #e3e5ea; background: #ffffff">
          <div class="d-flex flex-wrap align-center justify-space-between mb-3" style="gap: 12px">
            <div>
              <div class="d-flex align-center" style="gap: 8px">
                <v-chip small color="#eef1fb" text-color="#2347c8" class="font-weight-bold">POST</v-chip>
                <span class="font-weight-bold" style="font-size: 17px; color: #181a20">
                  {{ currentEndpoint.title }}
                </span>
              </div>
              <div class="mt-1" style="font-size: 14px; color: #4a4f5c">
                {{ currentEndpoint.description }}
              </div>
            </div>

            <v-btn
              color="primary"
              depressed
              :loading="loading"
              :disabled="loading"
              style="text-transform: none; font-weight: 600; padding: 0 20px"
              @click="sendRequest"
            >
              <v-icon left small>mdi-send</v-icon>
              ยิง API ทดสอบ
            </v-btn>
          </div>

          <!-- Resolved Full URL -->
          <div
            class="pa-3 mb-4 rounded-lg"
            style="background: #f8f9fb; border: 1px solid #e3e5ea; font-family: monospace; font-size: 13px; word-break: break-all"
          >
            {{ resolvedUrl }}
          </div>

          <!-- Path param (for Create/Update/Delete) -->
          <v-row v-if="currentEndpoint.hasActionParam" dense class="mb-2">
            <v-col cols="12" sm="4">
              <v-select
                v-model="actionParam"
                :items="['insert', 'update', 'delete']"
                label="Path Param: {action}"
                outlined
                dense
                hide-details
              />
            </v-col>
          </v-row>

          <!-- Query params (page, row) -->
          <v-row v-if="currentEndpoint.hasPagination" dense class="mb-3">
            <v-col cols="6" sm="3">
              <v-text-field
                v-model.number="queryPage"
                type="number"
                min="1"
                label="Query: page"
                outlined
                dense
                hide-details
              />
            </v-col>
            <v-col cols="6" sm="3">
              <v-text-field
                v-model.number="queryRow"
                type="number"
                min="1"
                label="Query: row"
                outlined
                dense
                hide-details
              />
            </v-col>
          </v-row>

          <!-- JSON Body Editor -->
          <div v-if="currentEndpoint.mode === 'json'">
            <div class="d-flex align-center justify-space-between mb-2">
              <span class="font-weight-medium" style="font-size: 14px; color: #343844">
                Request Body (application/json)
              </span>
              <div class="d-flex" style="gap: 8px">
                <v-btn text x-small color="primary" @click="formatJson">จัดรูปแบบ JSON</v-btn>
                <v-btn text x-small color="grey darken-1" @click="resetExample">รีเซ็ตค่าตัวอย่าง</v-btn>
              </div>
            </div>
            <v-textarea
              v-model="jsonBodyText"
              outlined
              rows="11"
              hide-details
              style="font-family: monospace; font-size: 13px; line-height: 1.5"
            />
            <div v-if="jsonError" class="mt-2" style="color: #b42318; font-size: 13px">
              {{ jsonError }}
            </div>
          </div>

          <!-- Multipart Form-Data Editor -->
          <div v-else>
            <div class="mb-2 font-weight-medium" style="font-size: 14px; color: #343844">
              Form-Data (multipart/form-data)
            </div>
            <v-row dense>
              <v-col cols="12" sm="7">
                <v-file-input
                  v-model="selectedFile"
                  outlined
                  dense
                  show-size
                  hide-details
                  label="เลือกไฟล์ Resume / รูปภาพ (file)"
                  accept=".pdf,.jpg,.jpeg,.png,.webp,.doc,.docx"
                />
              </v-col>
              <v-col v-if="currentEndpoint.hasAccountId" cols="12" sm="5">
                <v-text-field
                  v-model="accountId"
                  outlined
                  dense
                  hide-details
                  label="account_id (require)"
                  placeholder="เช่น test_01"
                />
              </v-col>
            </v-row>
          </div>

          <!-- Masked cURL Preview -->
          <details class="mt-4">
            <summary style="cursor: pointer; font-size: 13px; color: #4a4f5c; font-weight: 500">
              ดูตัวอย่างคำสั่ง cURL (ซ่อน apiKey อัตโนมัติ)
            </summary>
            <pre
              class="mt-2 pa-3 rounded-lg"
              style="background: #181a20; color: #e5e7eb; font-size: 12px; overflow-x: auto; white-space: pre-wrap"
            >{{ curlPreview }}</pre>
          </details>
        </v-card>

        <!-- Response Inspector -->
        <v-card outlined class="pa-5" style="border-radius: 12px; border-color: #e3e5ea; background: #ffffff">
          <div class="d-flex flex-wrap align-center justify-space-between mb-3" style="gap: 8px">
            <div class="d-flex align-center" style="gap: 10px">
              <span class="font-weight-bold" style="font-size: 16px; color: #181a20">Response</span>
              <v-chip
                v-if="responseMeta"
                small
                :color="responseMeta.ok ? '#ecfdf3' : '#fef3f2'"
                :text-color="responseMeta.ok ? '#067647' : '#b42318'"
                class="font-weight-bold"
              >
                {{ responseMeta.status }} {{ responseMeta.statusText }}
              </v-chip>
              <span v-if="responseMeta" style="font-size: 13px; color: #6b7280">
                {{ responseMeta.durationMs }} ms
              </span>
            </div>

            <v-btn
              v-if="responseText"
              outlined
              x-small
              color="primary"
              @click="copyResponse"
            >
              <v-icon left x-small>mdi-content-copy</v-icon>
              {{ copied ? "คัดลอกแล้ว" : "คัดลอก JSON" }}
            </v-btn>
          </div>

          <div
            v-if="!responseText && !loading"
            class="pa-6 text-center rounded-lg"
            style="background: #f8f9fb; border: 1px dashed #d0d5dd; color: #6b7280; font-size: 14px"
          >
            ยังไม่มีผลลัพธ์ — กรอก <code>apiKey</code> ด้านบน แล้วกด <strong>ยิง API ทดสอบ</strong>
          </div>

          <pre
            v-else
            class="pa-4 rounded-lg mb-0"
            style="background: #111827; color: #f3f4f6; font-family: monospace; font-size: 13px; line-height: 1.55; max-height: 540px; overflow: auto; white-space: pre-wrap; word-break: break-word"
          >{{ loading ? "กำลังส่งคำขอ..." : responseText }}</pre>
        </v-card>
      </v-col>
    </v-row>
  </div>
</template>

<script>
import { API_BASE_URL } from "@/services/api";

const ENVIRONMENTS = {
  uat: "https://unicorn.manageai.co.th/job-score",
};

const ENDPOINTS = [
  {
    id: "extraction",
    title: "1. Extraction job",
    description: "API สำหรับดึงข้อมูลจาก Job Description เป็น position entity ต่าง ๆ",
    pathTemplate: "/api/v1/extraction",
    mode: "json",
    hasPagination: false,
    hasActionParam: false,
    exampleBody: {
      text: "รายละเอียดงาน: รับสมัคร Digital Marketing Specialist เพื่อวางแผนกลยุทธ์ออนไลน์ คุณสมบัติที่ต้องการ: 1. การศึกษา: ปริญญาตรีสาขาการตลาด วารสารศาสตร์ หรือสาขาที่เกี่ยวข้อง 2. ทักษะยิงโฆษณา: สามารถบริหารจัดการโฆษณาผ่าน Facebook Ads และ Google Ads (ต้องได้ทั้งคู่) 3. ทักษะด้านเนื้อหา: สามารถเขียน Content ภาษาไทยได้สละสลวย และหากมีความสามารถด้านการตัดต่อวิดีโอด้วยโปรแกรม Adobe Premiere Pro หรือ CapCut อย่างใดอย่างหนึ่งจะพิจารณาเป็นพิเศษ 4. ภาษา: มีคะแนน TOEIC 600 ขึ้นไป หรือสามารถสื่อสารภาษาอังกฤษระดับธุรกิจได้",
      job_id: "test_01",
    },
  },
  {
    id: "job_action",
    title: "2. Create Update Delete",
    description: "API สำหรับ insert / update / delete ข้อมูล job",
    pathTemplate: "/api/v1/job/{action}",
    mode: "json",
    hasPagination: false,
    hasActionParam: true,
    exampleBody: {
      jobs: [
        {
          job_id: "test_04",
          position: "backend",
          detail: [
            {
              entity: "programing",
              entity_description: ["python"],
              weight: 6,
            },
          ],
          expiration_date: "2026-05-01",
        },
      ],
    },
  },
  {
    id: "scoring_all",
    title: "3. Text Scoring (User)",
    description: "คิด score จาก resume ที่เป็น text โดยอิงจากข้อมูล job ทั้งหมด",
    pathTemplate: "/api/v1/scoring-all",
    mode: "json",
    hasPagination: true,
    defaultRow: 3,
    hasActionParam: false,
    exampleBody: {
      text: "NAME: Techin Digital EDUCATION: B.Sc. in Computer Engineering, Graduated February 2026 CERTIFICATIONS: CompTIA Network+, Cisco Certified Support Technician (CCST) PROJECTS: Developed a Cloud-based Customer Relationship Management (CRM) system using React and Node.js as a Senior Project. Set up a secure Home Lab environment with VLANs, Firewalls, and VPN protocols. SKILLS: Knowledge of TCP/IP, DNS, DHCP, Network Security, and ERP concepts. EXPERIENCE: No professional work experience (Fresh Graduate seeking first opportunity).",
      account_id: "test_12",
    },
  },
  {
    id: "scoring_ocr",
    title: "4. File Scoring (User)",
    description: "คิด score จาก resume ที่เป็นไฟล์ (OCR + Scoring) โดยอิงจากข้อมูล job ทั้งหมด",
    pathTemplate: "/api/v1/scoring-ocr",
    mode: "multipart",
    hasPagination: true,
    defaultRow: 3,
    hasAccountId: true,
    defaultAccountId: "test_01",
  },
  {
    id: "ocr",
    title: "5. OCR",
    description: "API สำหรับดึงข้อความจากรูปหรือไฟล์",
    pathTemplate: "/api/v1/ocr",
    mode: "multipart",
    hasPagination: false,
    hasAccountId: false,
  },
  {
    id: "candidates",
    title: "6. Matching Resume (HR)",
    description: "API สำหรับหาผู้สมัครที่เหมาะกับงานตาม job_id",
    pathTemplate: "/api/v1/job/candidates",
    mode: "json",
    hasPagination: true,
    defaultRow: 10,
    hasActionParam: false,
    exampleBody: {
      job_id: "296",
    },
  },
  {
    id: "scoring_by_job",
    title: "7. Scoring by job",
    description: "API สำหรับคำนวณคะแนนตาม job_id ที่กำหนด",
    pathTemplate: "/api/v1/scoring-by-job",
    mode: "json",
    hasPagination: true,
    defaultRow: 10,
    hasActionParam: false,
    exampleBody: {
      job_id: "1014",
    },
  },
];

export default {
  name: "DebugView",
  data() {
    return {
      selectedEnv: "uat",
      apiKey: "",
      showApiKey: false,
      endpoints: ENDPOINTS,
      selectedId: "extraction",
      actionParam: "insert",
      queryPage: 1,
      queryRow: 3,
      jsonBodyText: JSON.stringify(ENDPOINTS[0].exampleBody, null, 2),
      jsonError: "",
      selectedFile: null,
      accountId: "test_01",
      loading: false,
      responseMeta: null,
      responseText: "",
      copied: false,
      callHistory: [],
    };
  },
  computed: {
    baseUrl() {
      return ENVIRONMENTS[this.selectedEnv] || ENVIRONMENTS.uat;
    },
    currentEndpoint() {
      return this.endpoints.find((e) => e.id === this.selectedId) || this.endpoints[0];
    },
    resolvedUrl() {
      let path = this.currentEndpoint.pathTemplate;
      if (this.currentEndpoint.hasActionParam) {
        path = path.replace("{action}", this.actionParam || "insert");
      }
      const url = `${this.baseUrl}${path}`;
      if (this.currentEndpoint.hasPagination) {
        const params = new URLSearchParams({
          page: String(this.queryPage || 1),
          row: String(this.queryRow || 20),
        });
        return `${url}?${params.toString()}`;
      }
      return url;
    },
    curlPreview() {
      if (this.currentEndpoint.mode === "multipart") {
        const lines = [
          `curl --location '${this.resolvedUrl}' \\`,
          `--header 'apiKey: ****' \\`,
          `--form 'file=@"/path/to/${this.selectedFile ? this.selectedFile.name : "resume.jpg"}"'`,
        ];
        if (this.currentEndpoint.hasAccountId) {
          lines[lines.length - 1] += " \\";
          lines.push(`--form 'account_id="${this.accountId || "test_01"}"'`);
        }
        return lines.join("\n");
      }
      return [
        `curl --location '${this.resolvedUrl}' \\`,
        `--header 'apiKey: ****' \\`,
        `--header 'Content-Type: application/json' \\`,
        `--data '${this.jsonBodyText}'`,
      ].join("\n");
    },
  },
  methods: {
    selectEndpoint(id) {
      this.selectedId = id;
      this.jsonError = "";
      const ep = this.endpoints.find((e) => e.id === id);
      if (!ep) return;
      if (ep.hasPagination) {
        this.queryPage = 1;
        this.queryRow = ep.defaultRow || 20;
      }
      if (ep.mode === "json") {
        this.jsonBodyText = JSON.stringify(ep.exampleBody || {}, null, 2);
      } else {
        this.accountId = ep.defaultAccountId || "test_01";
      }
    },
    resetExample() {
      this.jsonError = "";
      this.jsonBodyText = JSON.stringify(this.currentEndpoint.exampleBody || {}, null, 2);
    },
    formatJson() {
      try {
        const parsed = JSON.parse(this.jsonBodyText);
        this.jsonBodyText = JSON.stringify(parsed, null, 2);
        this.jsonError = "";
      } catch (e) {
        this.jsonError = `JSON ไม่ถูกต้อง: ${e.message}`;
      }
    },
    async sendRequest() {
      this.jsonError = "";
      if (!this.apiKey.trim()) {
        this.responseMeta = { ok: false, status: 400, statusText: "Missing apiKey", durationMs: 0 };
        this.responseText = JSON.stringify(
          { status: false, code: 400, message: "กรุณากรอก apiKey ก่อนยิงทดสอบ" },
          null,
          2
        );
        return;
      }

      const ep = this.currentEndpoint;
      let res;
      this.loading = true;

      try {
        if (ep.mode === "multipart") {
          if (!this.selectedFile) {
            this.responseMeta = { ok: false, status: 400, statusText: "Missing File", durationMs: 0 };
            this.responseText = JSON.stringify(
              { status: false, code: 400, message: "กรุณาเลือกไฟล์ก่อนยิง API" },
              null,
              2
            );
            this.loading = false;
            return;
          }
          const form = new FormData();
          form.append("targetUrl", this.resolvedUrl);
          form.append("method", "POST");
          form.append("mode", "multipart");
          const fields = {};
          if (ep.hasAccountId) {
            fields.account_id = this.accountId || "";
          }
          form.append("fields", JSON.stringify(fields));
          form.append("file", this.selectedFile);

          res = await fetch(`${API_BASE_URL}/api/debug/proxy`, {
            method: "POST",
            headers: {
              "x-debug-api-key": this.apiKey.trim(),
            },
            body: form,
          });
        } else {
          let parsedPayload;
          try {
            parsedPayload = JSON.parse(this.jsonBodyText);
          } catch (e) {
            this.jsonError = `JSON ไม่ถูกต้อง: ${e.message}`;
            this.loading = false;
            return;
          }

          res = await fetch(`${API_BASE_URL}/api/debug/proxy`, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "x-debug-api-key": this.apiKey.trim(),
            },
            body: JSON.stringify({
              targetUrl: this.resolvedUrl,
              method: "POST",
              mode: "json",
              payload: parsedPayload,
            }),
          });
        }

        const result = await res.json();
        this.responseMeta = {
          ok: Boolean(result.ok),
          status: result.status,
          statusText: result.statusText || "",
          durationMs: result.durationMs ?? 0,
        };
        this.responseText =
          typeof result.data === "string"
            ? result.data
            : JSON.stringify(result.data, null, 2);

        this.callHistory.unshift({
          title: ep.title,
          ok: Boolean(result.ok),
          status: result.status,
          durationMs: result.durationMs ?? 0,
          time: new Date().toLocaleTimeString("th-TH"),
          responseMeta: this.responseMeta,
          responseText: this.responseText,
        });
        if (this.callHistory.length > 20) this.callHistory.pop();
      } catch (err) {
        this.responseMeta = { ok: false, status: 500, statusText: "Network Error", durationMs: 0 };
        this.responseText = JSON.stringify(
          {
            status: false,
            code: 500,
            message: err?.message || "ไม่สามารถติดต่อ Local Gateway (port 4000) ได้",
          },
          null,
          2
        );
      } finally {
        this.loading = false;
      }
    },
    restoreHistoryItem(item) {
      this.responseMeta = item.responseMeta;
      this.responseText = item.responseText;
    },
    async copyResponse() {
      if (!this.responseText) return;
      try {
        await navigator.clipboard.writeText(this.responseText);
        this.copied = true;
        setTimeout(() => {
          this.copied = false;
        }, 1500);
      } catch {
        // ignore clipboard error
      }
    },
  },
};
</script>

<style scoped>
.debug-ep--active {
  background-color: #eef1fb !important;
}
</style>
