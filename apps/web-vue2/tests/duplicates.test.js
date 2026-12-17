import assert from "node:assert/strict";
import test from "node:test";
import {
  compareIdentities,
  normalizeEmail,
  normalizeName,
  normalizePhone,
  toIdentity,
} from "../src/utils/duplicates.js";

test("phone numbers match whatever their formatting", () => {
  for (const raw of ["081-234-5678", "+66 81 234 5678", "+66 (0)81-234-5678", "0066812345678", "๐๘๑-๒๓๔-๕๖๗๘"]) {
    assert.equal(normalizePhone(raw), "0812345678", raw);
  }
  assert.equal(normalizePhone("+66 2 123 4567"), "021234567");
  for (const raw of ["ไม่พบ", "", null, "0000000000", "1234"]) assert.equal(normalizePhone(raw), "");
});

test("emails and full names ignore case, titles and nicknames", () => {
  assert.equal(normalizeEmail(" Som@Example.com "), "som@example.com");
  assert.equal(normalizeEmail("ไม่พบ"), "");
  const key = normalizeName("สมชาย ใจดี");
  for (const raw of ["นายสมชาย  ใจดี", "นาย สมชาย ใจดี (ชาย)", "ดร. สมชาย ใจดี"]) {
    assert.equal(normalizeName(raw), key, raw);
  }
  assert.equal(normalizeName("Mr. John Smith"), normalizeName("JOHN SMITH"));
  assert.notEqual(normalizeName("Drew Barry"), normalizeName("ew Barry"));
  for (const raw of ["สมชาย", "ไม่พบในส่วนหัว", "ผู้สมัคร", ""]) assert.equal(normalizeName(raw), "");
});

test("email or phone is certain, a shared full name is only possible", () => {
  const a = toIdentity({ name: "สมชาย ใจดี", email: "s@x.co", phone: "0812345678" });
  assert.deepEqual(compareIdentities(a, toIdentity({ phone: "+66 81 234 5678" })), {
    level: "certain",
    reasons: ["phone"],
  });
  assert.equal(compareIdentities(a, toIdentity({ name: "นายสมชาย ใจดี" })).level, "possible");
  assert.equal(compareIdentities(a, toIdentity({ name: "มานี มีนา" })), null);
  assert.equal(compareIdentities(toIdentity({}), toIdentity({})), null);
});
