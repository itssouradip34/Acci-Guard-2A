// Structured i18n keys — English active now, Bengali (bn) and Hindi (hi) ready for translation review.
export type Lang = "en" | "bn" | "hi";

const DICT: Record<Lang, Record<string, string>> = {
  en: {
    appTitle: "Kolkata Road Safety Intelligence Platform (KRSIP)",
    appSubtitle: "Acci-GUARD Heavy-Vehicle Pre-Hazard Screening — Human Review Required",
    simBanner: "SIMULATED PROTOTYPE DATA — Flag & refer only. No automatic fines, stopping, or interception. Officer reviews every alert.",
    navQueue: "Alert Queue",
    navMap: "Site Map",
    navSensors: "Sensor Health",
    navAudit: "Audit Log",
    navAdmin: "Configuration",
    logout: "Sign out",
    footer: "Prototype — Acci-GUARD / KRSIP. No State Emblem or police insignia displayed without written authorisation. All thresholds are unvalidated placeholders (TODO).",
  },
  bn: {
    appTitle: "কলকাতা সড়ক নিরাপত্তা ইন্টেলিজেন্স প্ল্যাটফর্ম (KRSIP)",
    appSubtitle: "Acci-GUARD ভারী যানবাহন প্রাক-ঝুঁকি স্ক্রিনিং — অফিসারের পর্যালোচনা বাধ্যতামূলক",
    simBanner: "সিমুলেটেড প্রোটোটাইপ ডেটা — শুধুমাত্র সতর্কীকরণ ও রেফারেল। কোনো স্বয়ংক্রিয় জরিমানা নয়।",
    navQueue: "সতর্কতা তালিকা",
    navMap: "সাইট মানচিত্র",
    navSensors: "সেন্সর অবস্থা",
    navAudit: "অডিট লগ",
    navAdmin: "কনফিগারেশন",
    logout: "সাইন আউট",
    footer: "প্রোটোটাইপ — Acci-GUARD / KRSIP। লিখিত অনুমতি ছাড়া কোনো সরকারি প্রতীক ব্যবহৃত হয়নি।",
  },
  hi: {
    appTitle: "कोलकाता सड़क सुरक्षा इंटेलिजेंस प्लेटफॉर्म (KRSIP)",
    appSubtitle: "Acci-GUARD भारी वाहन पूर्व-जोखिम जांच — अधिकारी समीक्षा अनिवार्य",
    simBanner: "सिमुलेटेड प्रोटोटाइप डेटा — केवल चेतावनी एवं रेफरल। कोई स्वचालित चालान नहीं।",
    navQueue: "अलर्ट सूची",
    navMap: "साइट मानचित्र",
    navSensors: "सेंसर स्थिति",
    navAudit: "ऑडिट लॉग",
    navAdmin: "कॉन्फ़िगरेशन",
    logout: "साइन आउट",
    footer: "प्रोटोटाइप — Acci-GUARD / KRSIP। लिखित अनुमति के बिना किसी सरकारी प्रतीक का उपयोग नहीं।",
  },
};

export function t(lang: Lang, key: string): string {
  return DICT[lang][key] ?? DICT.en[key] ?? key;
}
