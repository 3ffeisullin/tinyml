const pptxgen = require("pptxgenjs");
// apply_theme.js comes from the pptx skill; set PPTX_APPLY_THEME to its path when rebuilding elsewhere.
const { applyTheme } = require(process.env.PPTX_APPLY_THEME || "/root/.claude/skills/synced/b236da28-ea1c-4b76-a720-d3053ff7bde5_2330c299-a6e6-412b-893d-f41720c691db/pptx/scripts/apply_theme.js");
const GLOSSARY = require("./glossary.js");

const THEME = {
  name: "Night Lab",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B1E3C", lt1: "FFFFFF", dk2: "2E3466", lt2: "EEF0F8",
    accent1: "5B5FC7", accent2: "F2A541", accent3: "3FA7A0", accent4: "C44E6A",
    accent5: "8E93C9", accent6: "8A8FA8", hlink: "5B5FC7", folHlink: "8E93C9",
  },
};
const H = THEME.colors; // hex, for charts and tables
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.title = "TinyML EEG Sleep Monitor — Final Presentation";
pres.author = "Farid Feisullin";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
// Append detailed notes and first-use acronym expansions (notes_extra.json, keyed by slide number).
const NOTES_EXTRA = require("./notes_extra.json");
{ const _addSlide = pres.addSlide.bind(pres); let _si = 0;
  pres.addSlide = (o) => { const s = _addSlide(o); const idx = ++_si; const _an = s.addNotes.bind(s);
    s.addNotes = (txt) => _an(NOTES_EXTRA[idx] ? txt + "\n\n" + NOTES_EXTRA[idx] : txt); return s; }; }

const FOOT = "TinyML EEG sleep monitor · Farid Feisullin · University of Kansas";

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: H.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.7, w: 11.7, h: 1.9, fontSize: 44, bold: true, color: "FFFFFF", valign: "bottom", align: "left", fontFace: "Cambria" }, text: "" } },
    { placeholder: { options: { name: "sub", type: "body", x: 0.8, y: 3.75, w: 11.7, h: 1.0, fontSize: 20, color: "C9CCF0", valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "SECTION_DARK",
  background: { color: H.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.9, w: 11.7, h: 1.2, fontSize: 40, bold: true, color: "FFFFFF", valign: "bottom", align: "left", fontFace: "Cambria" }, text: "" } },
    { text: { text: FOOT, options: { x: 0.6, y: 7.02, w: 9, h: 0.3, fontSize: 10, color: "B9BCE0", margin: 0 } } },
  ],
  slideNumber: { x: 12.15, y: 7.02, w: 0.6, h: 0.3, fontSize: 10, color: "B9BCE0", align: "right" },
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.95, fontSize: 28, bold: true, color: H.dk1, valign: "middle", align: "left", fontFace: "Cambria" }, text: "" } },
    { text: { text: FOOT, options: { x: 0.6, y: 7.02, w: 9, h: 0.3, fontSize: 10, color: H.accent6, margin: 0 } } },
  ],
  slideNumber: { x: 12.15, y: 7.02, w: 0.6, h: 0.3, fontSize: 10, color: H.accent6, align: "right" },
});

// ---------- helpers ----------
let n = 0;
function add(master, section, title, notes) {
  const s = pres.addSlide({ masterName: master, sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
}
function source(s, text) {
  s.addText(text, { x: 0.6, y: 6.62, w: 12.1, h: 0.32, fontSize: 10, color: C.accent6, isTextBox: true, margin: 0, objectName: "source" });
}
function stat(s, x, y, w, big, label, color, bigSize = 40) {
  s.addText(big, { x, y, w, h: 0.8, fontSize: bigSize, bold: true, color: color || C.accent1, fontFace: "Cambria", isTextBox: true, margin: 0, valign: "bottom", objectName: "stat value" });
  s.addText(label, { x, y: y + 0.85, w, h: 0.75, fontSize: 14, color: C.text1, isTextBox: true, margin: 0, valign: "top", objectName: "stat label" });
}
function card(s, x, y, w, h, head, body, opts = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: opts.fill || C.background2 }, line: { color: opts.fill || C.background2 }, objectName: "card" });
  s.addText(head, { x: x + 0.25, y: y + 0.18, w: w - 0.5, h: 0.5, fontSize: opts.headSize || 18, bold: true, color: opts.headColor || C.text1, isTextBox: true, margin: 0, valign: "top", objectName: "card head" });
  s.addText(body, { x: x + 0.25, y: y + 0.72, w: w - 0.5, h: h - 0.9, fontSize: opts.bodySize || 14, color: opts.bodyColor || C.text1, isTextBox: true, margin: 0, valign: "top", objectName: "card body" });
}
function tag(s, x, y, text, color) {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color: color || C.accent1 }, line: { color: color || C.accent1 }, objectName: "badge" });
  s.addText(text, { x, y, w: 0.5, h: 0.5, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle", isTextBox: true, margin: 0, objectName: "badge text" });
}
const axisFont = { catAxisLabelColor: H.dk1, valAxisLabelColor: H.accent6, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, dataLabelFontSize: 12, dataLabelColor: H.dk1, legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: H.dk1, titleFontFace: "+mn-lt" };

// =====================================================================
// 1 Title
pres.addSection({ title: "Opening" });
{
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Opening" });
  s.addText("A sleep lab on the forehead: staging sleep on an EEG headband of about $100", { placeholder: "title" });
  s.addText("Final presentation · Farid Feisullin · University of Kansas · Thursday 2026-12-10", { placeholder: "sub" });
  const items = [["0.724", "macro F1, best model on the board"], ["224 µs", "per sleep epoch, deployed model"], ["100 %", "board = laptop on a held-out night"]];
  items.forEach((it, i) => {
    const x = 0.8 + i * 3.9;
    s.addText(it[0], { x, y: 5.25, w: 3.6, h: 0.75, fontSize: 34, bold: true, color: C.accent2, fontFace: "Cambria", isTextBox: true, margin: 0, objectName: "title stat" });
    s.addText(it[1], { x, y: 6.0, w: 3.6, h: 0.5, fontSize: 14, color: "C9CCF0", isTextBox: true, margin: 0, objectName: "title stat label" });
  });
  s.addNotes("(About 30 seconds.) Hello, I'm Farid Feisullin. Over the semester I built a single-channel EEG headband that decides, on the device itself, which stage of sleep you are in every 30 seconds, and compares that with what an Oura Ring reports. The three numbers at the bottom are where it ended up: a small recurrent network scores 0.724 macro F1 and runs correctly on the board; the deployed model needs only 224 microseconds per epoch; and the board gives exactly the same stages as the reference software on a night the model never saw. In the next 20 minutes: why the problem matters, how the system works, what the experiments showed, and what's next. Technical terms are defined in the glossary at the end of the deck.");
}

// 1b Accomplishments
{
  const s = add("CONTENT", "Opening", "What was accomplished to date",
    "(About 45 seconds.) Before the details, here is what has been accomplished to date, in eight points; each comes back later in the talk. I designed a single-channel EEG headband with about 100 dollars of parts that runs on battery, brought it up on December 8 with a substitute amplifier, and on me the alpha rhythm doubled when I closed my eyes. The whole processing chain, from raw samples to a sleep stage every 30 seconds, runs on the board and matches the Python reference exactly on a night the model never saw. I trained an 8-bit sleep model from scratch that beats a random-forest baseline, and found and fixed a calibration flaw that would have broken it live. A fair comparison of six models on 78 people, measured on the board, found a better model, a small GRU, which goes in after the demo because its 8-bit version did not yet match the laptop closely enough on the board. For deep sleep I traced the cause of the 25-minute per-night error, and a slow-wave rule, which ran in the demo, cuts it to about 12 minutes. Around that sit the demo tools, the Oura app pulling my own ring data, and 118 automated tests.");
  const items = [
    ["A single-channel EEG headband, about $100", "AD8232 amplifier → 16-bit ADC → XIAO ESP32-S3, on battery; alpha doubles with eyes closed."],
    ["The whole chain runs on the board", "Filters, features and an int8 model every 30 s; 100 % match with Python on an unseen night."],
    ["An 8-bit sleep model trained from scratch", "Macro F1 0.707 vs 0.680 for a random forest; 6.3 KB, 224 µs per epoch."],
    ["A calibration flaw found and fixed", "Start-of-night calibration fell to about 0.45; running statistics keep 0.71."],
    ["A fair six-model comparison, 78 people", "Measured on the board: a small GRU scores 0.724; it goes in after the demo."],
    ["Deep sleep: cause found and fixed", "Per-night scaling hid slow-wave size; a slow-wave rule cuts the error 25.5 → 12.3 min."],
    ["Demo tools and my own ring data", "Signal-quality warning, replay and live screens; Oura app pulls twice a day."],
    ["Tested and rehearsed", "118 automated tests pass; Plan B rehearsed and timed twice."],
  ];
  items.forEach((it, i) => {
    const col = i < 4 ? 0 : 1, row = i % 4;
    const x = 0.6 + col * 6.2, y = 1.55 + row * 1.33;
    s.addShape(pres.shapes.OVAL, { x, y: y + 0.05, w: 0.46, h: 0.46, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: `accomplishment ${i + 1} marker` });
    s.addText(String(i + 1), { x, y: y + 0.05, w: 0.46, h: 0.46, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle", isTextBox: true, margin: 0 });
    s.addText(it[0], { x: x + 0.62, y, w: 5.3, h: 0.5, fontSize: 18, bold: true, color: C.text1, valign: "middle", isTextBox: true, margin: 0 });
    s.addText(it[1], { x: x + 0.62, y: y + 0.52, w: 5.3, h: 0.7, fontSize: 14, color: C.text2, valign: "top", isTextBox: true, margin: 0 });
  });
}

// 2 Problem
{
  const s = add("CONTENT", "Opening", "A ring guesses deep sleep; brain waves define it",
    "(About 1.5 minutes.) Deep sleep is defined by the brain: sleep scorers call a 30-second epoch deep sleep, N3, when large slow waves over 75 microvolts fill at least a fifth of it. The Oura Ring can't see brain waves; it infers stages from heart rate, heart-rate variability, temperature and movement. The studies on the left show what that means. In healthy adults the ring is right on average, but each night's number agrees poorly with the sleep lab: an agreement score of 0.32 out of 1. In teenagers it was off by 31 to 47 minutes a night, and across five trackers every deep-sleep error was above 20 percent. The sleep-medicine society says consumer trackers are not validated for diagnosis. To be fair, Oura is among the best-validated trackers. The problem is the number for one night, which is exactly what a user reads in the morning. So the goal: measure the signal deep sleep is actually defined by, on a small battery device, and compare it night by night with the ring.");
  stat(s, 0.6, 1.55, 3.6, "0.32", "Ring vs sleep lab, deep sleep per night (agreement, 1 = perfect)", C.accent4);
  stat(s, 0.6, 3.3, 3.6, "31–47 min", "Off per night in teenagers", C.accent4);
  stat(s, 0.6, 5.0, 3.6, "> 20 %", "Deep-sleep error, every one of five trackers", C.accent4);
  card(s, 4.8, 1.6, 7.9, 2.35, "How deep sleep is scored", "Each 30 s of the night gets a stage: Wake, N1, N2, N3 (deep) or REM. An epoch is deep sleep when slow waves (0.5–2 Hz) bigger than 75 µV fill at least 20 % of it. That is a brain-wave measurement.");
  card(s, 4.8, 4.15, 7.9, 2.3, "What the ring measures instead", "Heart rate, heart-rate variability, skin temperature and movement. Good for an average, weak for a single night. The sleep-medicine society (AASM): consumer trackers are not validated for diagnosis.");
  source(s, "Sources: Robbins et al., Sensors 2024 (ICC 0.32); Chee et al., Nat Sci Sleep 2021; Kainec et al., Sensors 2024; AASM position statement (Khosla), JCSM 2018");
}

// 3 Architecture
pres.addSection({ title: "How it works" });
{
  const s = add("CONTENT", "How it works", "Everything up to the sleep stage runs on the headband",
    "(About 1 minute.) Here is the whole system. On the headband, three gel electrodes pick up the forehead signal. A SparkFun AD8232 board amplifies it about 1,140 times; it stands in for the BioAmp EXG Pill, which is backordered, and needed no firmware change. The ADS1115 converts it to numbers about 242 times a second and tells the microcontroller each time a reading is ready. The XIAO ESP32-S3, a thumbnail-sized computer with two cores, filters the signal, computes features every second and runs an 8-bit neural network every 30 seconds. One core reads the converter, the other does the math. Only features and stages leave the headband, never raw EEG. Today the board talks to the laptop over USB; the Wi-Fi hub with dashboards is the design target after the demo. Separately, a small app on the laptop pulls my Oura data from Oura's cloud twice a day, so each night can be compared with the ring. Parts cost about 100 dollars, everything runs at 3.3 volts on battery.");
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 1.55, w: 12.1, h: 2.75, rectRadius: 0.15, fill: { color: C.background2 }, line: { color: C.background2 }, objectName: "headband container" });
  s.addText("ON THE HEADBAND · BATTERY ONLY · 3.3 V · ABOUT $100", { x: 0.85, y: 1.65, w: 11, h: 0.4, fontSize: 13, bold: true, color: C.accent1, isTextBox: true, margin: 0, charSpacing: 1 });
  const blocks = [["Electrodes", "Forehead (Fp1) vs mastoid, gel pads"], ["SparkFun AD8232", "Amplifies ~1,140×, 0.5–40 Hz (Pill stand-in)"], ["ADS1115 ADC", "16-bit, 242 samples/s measured, I2C, data-ready pin"], ["XIAO ESP32-S3", "Filters, 20 features/s, int8 model every 30 s"]];
  blocks.forEach((b, i) => {
    const x = 0.85 + i * 3.0;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 2.2, w: 2.55, h: 1.85, rectRadius: 0.1, fill: { color: i === 3 ? C.accent1 : C.background1 }, line: { color: C.accent1, width: 1.25 }, objectName: "block " + b[0] });
    s.addText(b[0], { x: x + 0.15, y: 2.3, w: 2.25, h: 0.55, fontSize: 16, bold: true, color: i === 3 ? C.background1 : C.text1, isTextBox: true, margin: 0, valign: "middle" });
    s.addText(b[1], { x: x + 0.15, y: 2.9, w: 2.25, h: 1.05, fontSize: 14, color: i === 3 ? C.background1 : C.text1, isTextBox: true, margin: 0, valign: "top" });
    if (i < 3) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 2.6, y: 2.93, w: 0.38, h: 0.38, fill: { color: C.accent2 }, line: { color: C.accent2 }, objectName: "arrow" });
  });
  s.addShape(pres.shapes.DOWN_ARROW, { x: 10.0, y: 4.38, w: 0.4, h: 0.5, fill: { color: C.accent2 }, line: { color: C.accent2 }, objectName: "arrow down" });
  card(s, 7.9, 4.95, 4.8, 1.55, "Laptop now, home hub later", "Features and 30 s stages only, over USB today; Wi-Fi hub with dashboards after the demo.", { bodySize: 14 });
  card(s, 0.6, 4.95, 6.9, 1.55, "Oura cloud → Oura app on the laptop", "Secure sign-in; pulls Farid's nights at 09:30 and 21:30, so each night can be compared with the ring.", { bodySize: 14 });
}

// 4 Electrodes + bring-up
{
  const s = add("CONTENT", "How it works", "Three electrodes, one forehead-to-mastoid channel",
    "(About 1 minute.) Three electrodes. The positive input sits on the forehead above the left eyebrow, position Fp1. The negative input is on the bone behind the opposite ear, the right mastoid. That forehead-to-mastoid lead is close to what sleep scorers use for deep sleep. The reference goes on the left mastoid or earlobe. The drawing faces you, so the person's left is on your right. Safety rule for the whole project: electrodes on a person only when the board runs on battery or through a USB isolator, and a projector or monitor plugged into the laptop counts as wall power. On the right, the bring-up on December 7 and 8, with the SparkFun AD8232 standing in for the Pill: 242 samples a second; a gain of 1,143, measured with a signal generator and nobody connected; 0.91 microvolts of alpha-band noise with the inputs shorted; and on me, on battery, alpha doubled with my eyes closed, three times out of three.");
  // head
  s.addShape(pres.shapes.OVAL, { x: 1.35, y: 1.6, w: 3.4, h: 4.3, fill: { color: C.background2 }, line: { color: C.accent5, width: 1.5 }, objectName: "head" });
  s.addShape(pres.shapes.OVAL, { x: 1.0, y: 3.35, w: 0.45, h: 0.95, fill: { color: C.background2 }, line: { color: C.accent5, width: 1.5 }, objectName: "ear right (viewer left)" });
  s.addShape(pres.shapes.OVAL, { x: 4.65, y: 3.35, w: 0.45, h: 0.95, fill: { color: C.background2 }, line: { color: C.accent5, width: 1.5 }, objectName: "ear left (viewer right)" });
  s.addShape(pres.shapes.ARC, { x: 3.2, y: 2.75, w: 0.8, h: 0.4, angleRange: [200, 340], line: { color: C.accent5, width: 1.5 }, objectName: "eyebrow left" });
  s.addShape(pres.shapes.ARC, { x: 2.1, y: 2.75, w: 0.8, h: 0.4, angleRange: [200, 340], line: { color: C.accent5, width: 1.5 }, objectName: "eyebrow right" });
  const dot = (x, y, color) => s.addShape(pres.shapes.OVAL, { x, y, w: 0.32, h: 0.32, fill: { color }, line: { color: C.background1, width: 1.5 }, objectName: "electrode" });
  dot(3.45, 2.3, C.accent2); dot(1.07, 4.35, C.accent3); dot(4.72, 4.35, C.accent1);
  s.addText([{ text: "IN+ · Fp1", options: { bold: true, color: C.text1, breakLine: true } }, { text: "forehead, above the left eyebrow", options: { color: C.text1 } }], { x: 3.95, y: 1.55, w: 3.0, h: 0.75, fontSize: 14, isTextBox: true, margin: 0 });
  s.addText([{ text: "IN− · right mastoid", options: { bold: true, breakLine: true } }, { text: "behind the opposite ear" }], { x: 0.6, y: 5.95, w: 2.8, h: 0.65, fontSize: 14, color: C.text1, isTextBox: true, margin: 0 });
  s.addText([{ text: "REF · left mastoid", options: { bold: true, breakLine: true } }, { text: "or the left earlobe" }], { x: 3.9, y: 5.95, w: 2.8, h: 0.65, fontSize: 14, color: C.text1, isTextBox: true, margin: 0 });
  // right: bring-up results
  card(s, 7.2, 1.55, 5.5, 3.0, "Bring-up results, 12-07 and 12-08", "Real sample rate: 242.1 Hz (set 250; ADC clock ±10 %)\nAD8232 gain: 1,143 at 10 Hz, flat ±3 % from 1 to 30 Hz\nResting output: 1.64 V (reference 1.64 V)\nShorted-input alpha noise: 0.91 µV (gate ≤ 1 µV)\nEyes-closed alpha on me: 2.0–2.2×, 3 of 3\nAwake levels vs Sleep-EDF: 3 of 3 criteria pass", { bodySize: 14 });
  card(s, 7.2, 4.75, 5.5, 1.75, "Safety rule", "Electrodes on a person only on battery or through the USB isolator. A projector counts as wall power.", { fill: "FBEBEE", headColor: C.accent4 });
}

// 5 Pipeline
{
  const s = add("CONTENT", "How it works", "From 250 samples a second to one stage every 30 s",
    "(About 1 minute.) This is the signal chain the board runs, left to right. First, four filters clean every sample: notches remove 60 and 120 hertz hum from the wall power, a high-pass removes slow drift below half a hertz, and a low-pass removes noise above 45 hertz. Second, every second the board takes the last two seconds of signal, fades its edges with a Hann window and splits it into frequencies with an FFT. Third, it computes 20 features from that: how much power sits in each brain-wave band, from delta for deep sleep up to gamma, plus ratios and two shape measures. Fourth, every 30 seconds it summarises those into 30 epoch features and standardises them against the night so far. Finally the model takes the current epoch plus the two before it, 90 numbers, and outputs one of five stages. Every parameter lives in one Python config file, and the firmware is generated from it, so the laptop and the board can't drift apart.");
  const steps = [
    ["1", "Filter every sample", "Notch 60 and 120 Hz; high-pass 0.5 Hz; low-pass 45 Hz. 17 µs per sample."],
    ["2", "2 s windows, every 1 s", "Hann window, 512-point FFT: the signal split into frequencies."],
    ["3", "20 features per second", "Power in 6 bands (delta to gamma), ratios, skew, kurtosis."],
    ["4", "30 features per epoch", "Summarised every 30 s, standardised against the night so far."],
    ["5", "int8 model → stage", "Current + 2 previous epochs (90 inputs) → W, N1, N2, N3 or REM."],
  ];
  steps.forEach((st, i) => {
    const x = 0.6 + i * 2.47;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.75, w: 2.25, h: 3.55, rectRadius: 0.12, fill: { color: i === 4 ? C.accent1 : C.background2 }, line: { color: i === 4 ? C.accent1 : C.background2 }, objectName: "step " + st[0] });
    tag(s, x + 0.2, 1.95, st[0], i === 4 ? C.accent2 : C.accent1);
    s.addText(st[1], { x: x + 0.2, y: 2.6, w: 1.9, h: 0.85, fontSize: 16, bold: true, color: i === 4 ? C.background1 : C.text1, isTextBox: true, margin: 0, valign: "top" });
    s.addText(st[2], { x: x + 0.2, y: 3.5, w: 1.9, h: 1.7, fontSize: 14, color: i === 4 ? C.background1 : C.text1, isTextBox: true, margin: 0, valign: "top" });
  });
  s.addText("Every parameter lives in one file (eegml/config.py); the firmware is generated from it. The board matches the Python reference within 0.4 % of tolerance on all 20 features.", { x: 0.6, y: 5.55, w: 12.1, h: 0.8, fontSize: 16, italic: true, color: C.text2, isTextBox: true, margin: 0 });
  source(s, "Sources: eegml/config.py; reports/xiao_feature_parity_2026-11-21.txt");
}

// 6 Data and training
pres.addSection({ title: "Results" });
{
  const s = add("CONTENT", "Results", "Trained on expert-scored nights, tested on unseen people",
    "(About 1 minute.) The model is trained from scratch on Sleep-EDF, a free public dataset of overnight recordings, where sleep technicians scored every 30 seconds by hand. Its Fpz-Cz channel is close to our forehead lead. The first model used 20 people and 20,626 scored epochs; the later comparison used all 78 people with that channel, 153 nights. The testing rule matters most: five-fold cross-validation, split by person. The people are divided into five groups; the model trains on four groups and is tested on the fifth, five times over, so every score comes from people the model never saw. The deployed model is a small dense network: 90 inputs, hidden layers of 32 and 16 units, five outputs, 3,525 weights in total, stored as 8-bit integers in 6.3 kilobytes.");
  // fold diagram
  s.addText("5-fold cross-validation, split by person", { x: 0.6, y: 1.55, w: 6, h: 0.4, fontSize: 16, bold: true, color: C.text1, isTextBox: true, margin: 0 });
  for (let r = 0; r < 5; r++) {
    s.addText("Round " + (r + 1), { x: 0.6, y: 2.1 + r * 0.62, w: 1.1, h: 0.5, fontSize: 14, color: C.text1, isTextBox: true, margin: 0, valign: "middle" });
    for (let c = 0; c < 5; c++) {
      const test = r === c;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 1.75 + c * 0.95, y: 2.1 + r * 0.62, w: 0.85, h: 0.5, rectRadius: 0.06, fill: { color: test ? C.accent2 : C.accent5 }, line: { color: test ? C.accent2 : C.accent5 }, objectName: "fold cell" });
    }
  }
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 1.75, y: 5.35, w: 0.3, h: 0.3, rectRadius: 0.04, fill: { color: C.accent5 }, line: { color: C.accent5 } });
  s.addText("train", { x: 2.12, y: 5.33, w: 0.9, h: 0.34, fontSize: 14, color: C.text1, isTextBox: true, margin: 0 });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 3.05, y: 5.35, w: 0.3, h: 0.3, rectRadius: 0.04, fill: { color: C.accent2 }, line: { color: C.accent2 } });
  s.addText("test: people never seen", { x: 3.42, y: 5.33, w: 2.6, h: 0.34, fontSize: 14, color: C.text1, isTextBox: true, margin: 0 });
  // right: data + model
  card(s, 6.95, 1.55, 5.75, 2.2, "Data: Sleep-EDF (PhysioNet)", "Expert-scored overnight recordings, Fpz-Cz channel. First model: 20 people, 20,626 epochs. Comparison: 78 people, 153 nights, 195,469 epochs.");
  card(s, 6.95, 3.95, 5.75, 2.5, "Deployed model: a small dense network", "90 inputs → 32 → 16 → 5 stages; 3,525 weights; 8-bit integers (int8), 6.3 KB. Inputs are standardised with running statistics, as on the device.");
  source(s, "Sources: docs/model-provenance.md; reports/sleep_model.md; reports/model_comparison.md");
}

// 7 Calibration finding
{
  const s = add("CONTENT", "Results", "Calibrating at bedtime broke the model; running stats fixed it",
    "(About 1 minute.) One of the most useful findings. The first model was standardised with each night's whole-night average and spread, the top bar, 0.74 macro F1. But the device can't know the whole night in advance. The obvious fix, calibrating on the first minutes of the night, collapses the score to about 0.45, worse than the random forest, because those first minutes are mostly wake and look nothing like sleep. The fix that works: running statistics, an average and spread updated after every epoch, used the same way in training and on the device. That keeps 0.71, the amber bar, and it is what the board runs. The requirement itself was changed because of this result.");
  const labels = ["Whole-night statistics (not possible live)", "Calibrate on first 60 s", "Calibrate on first 5 min", "Calibrate on first 10 min", "Running stats, whole-night model", "Trained + tested on first 5 min", "Trained + tested on running stats (deployed)", "Random forest, no standardisation"];
  const vals = [0.740, 0.450, 0.462, 0.445, 0.654, 0.602, 0.710, 0.680];
  s.addChart(pres.charts.BAR, [{ name: "Macro F1", labels, values: vals }], {
    x: 0.6, y: 1.5, w: 8.6, h: 5.05, barDir: "bar", catAxisOrientation: "maxMin", valAxisMinVal: 0, valAxisMaxVal: 0.8, valAxisMajorUnit: 0.2,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", chartColors: [H.accent5, H.accent4, H.accent4, H.accent4, H.accent5, H.accent5, H.accent2, H.accent6],
    valGridLine: { color: "E3E5EF", size: 0.75 }, catGridLine: { style: "none" }, showLegend: false, barGapWidthPct: 45,
    showTitle: true, title: "Macro F1 by way of standardising the inputs (float net, 20 people, 5 folds)", titleFontSize: 13, titleColor: H.dk1, ...axisFont,
  });
  card(s, 9.5, 1.6, 3.2, 4.85, "Why it failed", "The first minutes of a night are mostly wake, so a calibration taken then scales every sleep epoch wrongly.\n\nRunning statistics adapt as the night goes on, and the model is trained with them too.");
  source(s, "Source: reports/calibration_ablation.md (rows 2–5 use the model trained on whole-night statistics)");
}

// 8 Model vs RF
{
  const s = add("CONTENT", "Results", "The 8-bit net beats the forest where it matters: light sleep",
    "(About 1 minute.) This compares the deployed 8-bit network with the random-forest baseline, on the 20 people, by recall per stage: the share of each true stage the model found. Overall accuracy is almost the same, but macro F1, which counts every stage equally, is 0.707 against 0.680. The difference is light sleep, N1, the hardest stage: the network finds 43 percent of it, the forest 20 percent. The forest is better at wake and slightly at N2 and deep sleep. Shrinking the model to 8-bit integers barely changes anything: float and int8 agree on 98.7 percent of epochs, above the 98 percent requirement.");
  s.addChart(pres.charts.BAR, [
    { name: "Dense net, int8 (deployed)", labels: ["Wake", "N1", "N2", "N3 (deep)", "REM"], values: [0.78, 0.43, 0.78, 0.80, 0.81] },
    { name: "Random forest baseline", labels: ["Wake", "N1", "N2", "N3 (deep)", "REM"], values: [0.84, 0.20, 0.85, 0.83, 0.68] },
  ], {
    x: 0.6, y: 1.5, w: 8.2, h: 5.05, barDir: "col", barGrouping: "clustered", chartColors: [H.accent1, H.accent6], valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.2,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", valGridLine: { color: "E3E5EF", size: 0.75 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "b", showTitle: true, title: "Recall per stage (share of each true stage found), 20 people, 5 folds", titleFontSize: 13, titleColor: H.dk1, barGapWidthPct: 60, ...axisFont,
  });
  stat(s, 9.2, 1.6, 3.5, "0.707", "Macro F1, int8 net (random forest 0.680)", C.accent1);
  stat(s, 9.2, 3.25, 3.5, "0.43", "N1 recall (random forest 0.20)", C.accent1);
  stat(s, 9.2, 4.9, 3.5, "98.7 %", "Float and int8 agree (requirement ≥ 98 %)", C.accent3);
  source(s, "Sources: reports/sleep_model.md; reports/sleep_edf_baseline.md");
}

// 9 Model comparison
{
  const s = add("CONTENT", "Results", "On 78 people, a small GRU beats the deployed net by 0.039",
    "(About 1.5 minutes.) To find out whether a better model would fit, I compared six candidate models under one fair protocol: all 78 people, the same five folds for every candidate, only the current and past epochs, at most 12 tuning settings each, chosen on separate validation people, three random seeds, and scored on the 8-bit versions. Note the axis starts at 0.6 so the differences are visible. Scores are lower than on the first 20 people because this set is harder; on the same 20 people the deployed model scores 0.716. The models that see more of the past, two temporal convolutional networks and the GRU, beat the deployed net by 0.03 to 0.04. The GRU, a network with memory that runs one epoch at a time, is best at 0.724, and its seed range is far wider apart than the deployed model's 0.003 noise. The table on the right is the catch: a model only counts if the board computes the same answers as the laptop. LightGBM needs 1.2 megabytes, the windowed TCN gives different numbers on the board. Decision: switch to the GRU after the demo, not before.");
  const labels = ["C0 deployed net", "C0-tuned 64/32", "C1 + HMM", "C2 windowed TCN", "C2b streaming TCN", "C2c GRU", "C3 LightGBM"];
  s.addChart(pres.charts.BAR, [{ name: "Macro F1", labels, values: [0.685, 0.694, 0.699, 0.716, 0.713, 0.724, 0.705] }], {
    x: 0.6, y: 1.5, w: 6.6, h: 5.05, barDir: "bar", catAxisOrientation: "maxMin", valAxisMinVal: 0.6, valAxisMaxVal: 0.74, valAxisMajorUnit: 0.02,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000", chartColors: [H.accent6, H.accent5, H.accent5, H.accent4, H.accent5, H.accent2, H.accent4],
    valGridLine: { color: "E3E5EF", size: 0.75 }, catGridLine: { style: "none" }, showLegend: false, barGapWidthPct: 40,
    showTitle: true, title: "Macro F1, int8, mean of 3 seeds (axis starts at 0.60)", titleFontSize: 13, titleColor: H.dk1, ...axisFont,
  });
  const hdr = { bold: true, color: "FFFFFF", fill: { color: H.dk1 }, fontSize: 13 };
  const rows = [
    [{ text: "Candidate", options: hdr }, { text: "Runs right on the board?", options: hdr }],
    ["C0 deployed net", "Yes: exact"],
    ["C0-tuned 64/32", "Yes: exact"],
    ["C1 + HMM", "Yes (smoothing on laptop so far)"],
    [{ text: "C2 windowed TCN", options: { color: H.accent4 } }, { text: "No: answers differ, up to 44 steps", options: { color: H.accent4 } }],
    ["C2b streaming TCN", "Yes: exact, whole night 100 %"],
    [{ text: "C2c GRU", options: { bold: true } }, { text: "Yes: ≤ 3 steps, whole night 99.9 %", options: { bold: true } }],
    [{ text: "C3 LightGBM", options: { color: H.accent4 } }, { text: "No: needs 1.2 MB of flash (64 KB)", options: { color: H.accent4 } }],
  ];
  s.addTable(rows, { x: 7.5, y: 1.6, w: 5.2, colW: [1.9, 3.3], fontSize: 13, color: H.dk1, fontFace: "Calibri", border: { type: "solid", pt: 0.75, color: "D5D8E6" }, rowH: 0.52, valign: "middle", margin: 0.06 });
  s.addText("Decision: GRU after the demo (board = laptop on only 99.5 %). Deep sleep barely moves (25.1 vs 25.5 min).", { x: 7.5, y: 5.95, w: 5.2, h: 0.6, fontSize: 14, bold: true, color: C.accent1, isTextBox: true, margin: 0 });
  source(s, "Sources: reports/model_comparison.md; reports/xiao_model_bench_2026-11-28.txt; reports/xiao_step_replay_2026-11-28.txt (78 people, 153 nights, 195,469 epochs)");
}

// 10 Measured on the board
{
  const s = add("CONTENT", "Results", "On the board: tiny costs, and estimates wrong both ways",
    "(About 1 minute.) Everything here was measured on the XIAO itself. The deployed model takes 224 microseconds per epoch against a 50-millisecond limit, uses 956 bytes of working memory out of 32 kilobytes, and 6.3 kilobytes of flash out of 64. Two surprises. First, the laptop's memory estimates were four to fifteen times too high; going by them I would have ruled out models that actually fit easily. Second, in the other direction: the estimate said the windowed TCN fits, and it does, but the board computes different answers, because the converter turns its dilated convolutions into operations the microcontroller library computes differently. The streaming form of the same network avoids them and matches exactly. Lesson: measure on the board and compare answers, don't trust estimates.");
  stat(s, 0.6, 1.6, 3.8, "224 µs", "per epoch, of a 50 ms limit (0.4 %)");
  stat(s, 4.75, 1.6, 3.8, "956 B", "working memory (arena), of 32 KB (2.9 %)");
  stat(s, 8.9, 1.6, 3.8, "6.3 KB", "model size, of 64 KB flash (9.7 %)");
  card(s, 0.6, 3.55, 5.9, 2.9, "Memory estimates: 4–15× too high", "Deployed net: 7,168 B estimated, 956 B used.\nWindowed TCN: 35.8 KB estimated, 4,732 B used.\nEvery candidate fits: at most 2.8 KB arena, 2.2 ms, 19 KB flash.");
  card(s, 6.8, 3.55, 5.9, 2.9, "But one model gave wrong answers", "Windowed TCN: 0 of 8 test outputs exact, up to 44 steps off.\nStreaming TCN: 1,025 of 1,025 stages match on a held-out night.\nGRU: 1,024 of 1,025 (99.9 %).", { fill: "FBEBEE", headColor: C.accent4 });
  source(s, "Sources: reports/xiao_bench_2026-11-21.txt; reports/xiao_model_bench_2026-11-28.txt; reports/xiao_step_replay_2026-11-28.txt");
}

// 11 Whole chain
{
  const s = add("CONTENT", "Results", "A whole night on the board matches the laptop every epoch",
    "(About 1 minute.) This is the end-to-end proof. I streamed the raw samples of a whole night, 8.5 hours from a person the model never trained on, into the board over USB. The board did everything itself: filters, features, standardisation and the model. Its stage equalled the Python reference on all 1,023 epochs. Each 30-second epoch took about 281 milliseconds, roughly a hundred times faster than real time. The live acquisition firmware, the part that reads the converter on one core and processes on the other, ran 335 seconds from a test source with zero missed samples. On the right is the demo screen: the experts' hypnogram on top and the board's stages building up below it.");
  stat(s, 0.6, 1.6, 2.9, "1,023", "epochs replayed (8.5 h, unseen person)");
  stat(s, 0.6, 3.25, 2.9, "100 %", "same stage as Python", C.accent3);
  stat(s, 0.6, 4.9, 2.9, "0 missed", "samples in 335 s of live acquisition", C.accent3, 34);
  s.addImage({ path: "img/demo_replay_sc20_2026-11-22.png", x: 3.8, y: 1.6, w: 8.9, h: 8.9 * 858 / 1540, altText: "Demo screen: experts' hypnogram and the board's stages for a replayed night", objectName: "replay screen" });
  source(s, "Sources: reports/replay_sc20.md; reports/xiao_live_fake_2026-11-22.txt; screen: reports/demo_replay_sc20_2026-11-22.png");
}

// 12 Deep sleep
pres.addSection({ title: "Deep sleep" });
{
  const order = [["SC08", 175, 112], ["SC18", 145.5, 95], ["SC00", 110, 75.5], ["SC17", 107.5, 98.5], ["SC15", 88.5, 107.5], ["SC09", 85, 72.5], ["SC16", 82.5, 64.5], ["SC07", 81, 89], ["SC14", 75.5, 70.5], ["SC13", 73.5, 93], ["SC06", 68, 69], ["SC05", 67.5, 76], ["SC11", 64.5, 46], ["SC19", 55, 75.5], ["SC12", 53.5, 103.5], ["SC01", 52.5, 61], ["SC02", 47.5, 93], ["SC03", 28.5, 79.5], ["SC04", 26.5, 45], ["SC10", 3, 46.5]];
  const s = add("CONTENT", "Deep sleep", "Deep sleep: expert-level per epoch, ~25 min off per night",
    "(About 1.5 minutes.) Deep sleep is the project's lead topic, so two views. Per 30-second epoch, the model finds 80 percent of deep-sleep epochs, and 76 percent of what it calls deep sleep is right. That is in the range of human experts, who agree on only about 67 percent of deep-sleep epochs. But a user reads the total per night, and the chart shows the nights sorted by how much deep sleep the experts scored. On average the model is right, plus 4 minutes. Night by night it is about 25 minutes off, and look at the pattern: it under-calls the nights with the most deep sleep on the left and over-calls the nights with the least on the right. It pulls every night toward the average. Experts' deep sleep ranges from under 1 to 43 percent of sleep; the model's only from 9 to 34 percent. The next slide explains why.");
  s.addChart(pres.charts.BAR, [
    { name: "Experts", labels: order.map(o => o[0]), values: order.map(o => o[1]) },
    { name: "Model (int8)", labels: order.map(o => o[0]), values: order.map(o => o[2]) },
  ], {
    x: 0.6, y: 1.5, w: 8.6, h: 5.05, barDir: "col", barGrouping: "clustered", chartColors: [H.accent6, H.accent1], valAxisMinVal: 0, valAxisMaxVal: 180, valAxisMajorUnit: 30,
    valGridLine: { color: "E3E5EF", size: 0.75 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b", barGapWidthPct: 35,
    showTitle: true, title: "Deep sleep per night, minutes: 20 people, sorted by the experts' value", titleFontSize: 13, titleColor: H.dk1, ...axisFont, catAxisLabelFontSize: 10, catAxisLabelRotate: -45,
  });
  stat(s, 9.5, 1.6, 3.2, "0.80 / 0.76", "per epoch: recall / precision (experts agree ~67 %)", C.accent3, 32);
  stat(s, 9.5, 3.25, 3.2, "+4.1 min", "bias: right on average", C.accent3, 32);
  stat(s, 9.5, 4.9, 3.2, "25.2 min", "typical miss per night (worst −63)", C.accent4, 32);
  source(s, "Sources: reports/stage_minutes.md; docs/deep-sleep.md");
}

// 13 Why: scaling
{
  const s = add("CONTENT", "Deep sleep", "Why: scaling each night to itself hides slow-wave size",
    "(About 1 minute.) The cause. Deep sleep is defined by absolute size: waves over 75 microvolts. But the model sees each night standardised against itself, so a night with few big slow waves still has its own most delta-heavy epochs, and those get called deep sleep. That is why every night is pulled toward the average. The test: keep everything the same and change only the input scaling. Keeping the absolute microvolt level cuts the deep-sleep error from 24.6 to 20.4 minutes and raises the night-to-night correlation from 0.65 to 0.82, with no loss of macro F1. But REM and total sleep get worse. And in the 78-person comparison, no model got the deep-sleep error below about 23 minutes. So the limit is the features, not the model. The fix, on the right: a slow-wave rule brings absolute size back only for the N2-or-N3 decision, cutting the error from 25.5 to 12.3 minutes per night on 78 people, with REM and total sleep unchanged. On the board, with the rule, the board matched Python on 100 percent of the held-out night. On the headband it needs the gain calibration.");
  const hdr = { bold: true, color: "FFFFFF", fill: { color: H.dk1 }, fontSize: 14 };
  const rows = [
    [{ text: "Input scaling (float net)", options: hdr }, { text: "Macro F1", options: hdr }, { text: "Deep-sleep error", options: hdr }, { text: "Deep-sleep r", options: hdr }, { text: "REM error", options: hdr }, { text: "Total-sleep error", options: hdr }],
    ["Per night, running (deployed)", "0.717", "24.6 min", "0.65", "18.1 min", "22.6 min"],
    [{ text: "Fixed: keeps absolute µV", options: { bold: true } }, "0.720", { text: "20.4 min", options: { bold: true, color: H.accent3 } }, { text: "0.82", options: { bold: true, color: H.accent3 } }, { text: "28.0 min", options: { color: H.accent4 } }, { text: "28.1 min", options: { color: H.accent4 } }],
    ["Both, side by side", "0.725", "24.2 min", "0.69", "15.7 min", "31.4 min"],
  ];
  s.addTable(rows, { x: 0.6, y: 1.65, w: 12.1, colW: [3.6, 1.5, 1.85, 1.55, 1.6, 2.0], fontSize: 14, color: H.dk1, fontFace: "Calibri", border: { type: "solid", pt: 0.75, color: "D5D8E6" }, rowH: 0.6, valign: "middle", margin: 0.08 });
  card(s, 0.6, 4.4, 5.9, 2.05, "No model fixed it", "Across all 78-person candidates, the best deep-sleep error is about 23 min per night. The limit is the features, not the model.");
  card(s, 6.8, 4.4, 5.9, 2.05, "Fix: a slow-wave rule, 25.5 → 12.3 min", "Re-decides N2 vs N3 from slow-wave coverage above 55 µV; 78 people, r 0.66 → 0.88; board = Python 100 %. Sleep-EDF; on the headband after an overnight montage factor.", { fill: C.accent1, headColor: C.background1, bodyColor: C.background1 });
  source(s, "Sources: reports/deep_sleep_scale_ablation.md (20 people, 5 folds, mean absolute error per night); reports/model_comparison.md");
}

// 14 Demo + live
pres.addSection({ title: "Demo and the ring" });
{
  const s = add("CONTENT", "Demo and the ring", "The demo on 12-10: [Plan A with the live headband / Plan B]",
    "(About 1 minute.) [Update after the demo.] The demo on December 10 had four parts: a held-out night staged by the board in about three minutes, identical to Python on every epoch; the live signal, where alpha power rises when the eyes close and the quality banner reacts to a blink; the Oura nights; and a one-minute summary. Plan B, rehearsed on November 23 and timed again on November 30 (replay 2 minutes 52 seconds, board equal to PC on every epoch), ran the same with the board's test source instead of the headband. Both parts of the Plan A gate passed on December 8, so Plan A was eligible; Farid chose between A and B at the December 9 dry run. The screenshot is the live screen on that test source, which is why its banner says mains hum: the test signal carries 60 hertz on purpose, and the quality check catches it. [Replace with a screenshot of the real headband signal if Plan A ran, and fill in the results on the right.]");
  s.addImage({ path: "img/demo_live_fake_2026-11-22.png", x: 0.6, y: 1.6, w: 7.6, h: 7.6 * 858 / 1540, altText: "Live demo screen: band powers each second, relative alpha, sample rate and signal checks", objectName: "live screen" });
  s.addText("Live screen on the board's test source, 2026-11-22 [replace with the headband]", { x: 0.6, y: 5.95, w: 7.6, h: 0.4, fontSize: 12, italic: true, color: C.accent6, isTextBox: true, margin: 0 });
  card(s, 8.5, 1.6, 4.2, 4.85, "Results on the day", "Plan run: [A / B]\nHeld-out night: 100 % board = Python\nAlpha with eyes closed: [rose / did not] (12-08: 2.0–2.2×)\nQuality banner on a blink: [reacted / did not]\nOura segment: [own nights / sample nights]", { bodySize: 14 });
  source(s, "Sources: docs/demo-runbook.md; reports/demo_live_fake_2026-11-22.png");
}

// 15 Oura
{
  const s = add("CONTENT", "Demo and the ring", "In eight nights the ring's deep sleep ranged from 5.5 to 49 min",
    "(About 1 minute.) These are my own Oura nights, pulled automatically by the app; I decided to show my own data. In eight nights the ring's deep sleep went from 44 minutes down to 9.5 and 5.5, stayed under 25 minutes for four nights in a row, the amber bars, and then jumped to 49 minutes, the most of all, in a short night of just over five hours. The average is 27 minutes. Were those swings real? The ring can't tell us, because it doesn't see brain waves. That is exactly the kind of single-night number the headband is built to check. The same-night comparison needs an overnight recording on battery, which comes next. One more point: Oura's API terms restrict AI processing of its data, so the ring's stages are compared with the headband's but not used for training until those terms are reviewed.");
  s.addChart(pres.charts.BAR, [{ name: "Oura deep sleep (min)", labels: ["11-22", "11-23", "11-24", "11-25", "11-27", "11-28", "11-29", "11-30"], values: [44, 27, 37.5, 24, 9.5, 5.5, 20, 49] }], {
    x: 0.6, y: 1.5, w: 7.6, h: 5.05, barDir: "col", valAxisMinVal: 0, valAxisMaxVal: 60, valAxisMajorUnit: 10, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.#",
    chartColors: [H.accent5, H.accent5, H.accent5, H.accent2, H.accent2, H.accent2, H.accent2, H.accent5], valGridLine: { color: "E3E5EF", size: 0.75 }, catGridLine: { style: "none" }, showLegend: false, barGapWidthPct: 50,
    showTitle: true, title: "Oura Ring, deep sleep per night in minutes, by morning (Farid's own ring)", titleFontSize: 13, titleColor: H.dk1, ...axisFont,
  });
  card(s, 8.5, 1.6, 4.2, 2.3, "The app runs on its own", "Secure sign-in; pulls at 09:30 and 21:30; 12 nights by 12-05, the first eight shown (no record for 11-26). [Update before the talk.]");
  card(s, 8.5, 4.1, 4.2, 2.35, "Next: same-night comparison", "Overnight recording on battery next to the ring. Ring stages are compared, not used for training.");
  source(s, "Sources: hub/oura_app; reports/oura_live_2026-11-27.png; Farid decided on 2026-11-24 that his own Oura data may be shown");
}

// 16 Lessons
pres.addSection({ title: "Wrap-up" });
{
  const s = add("CONTENT", "Wrap-up", "What the board taught me that the laptop didn't",
    "(About 1 minute.) Four engineering lessons. One: the board's library needs per-tensor 8-bit quantisation, so the converter settings must match the runtime, not just the laptop interpreter. Two: the library reuses its input buffer, so the input has to be copied in before every inference, or a stale input gets classified. Three: 32-bit floating-point filters weren't accurate enough; the half-hertz high-pass filter is very sensitive, and one feature came out at 2.3 times its tolerance, so the filters now run in double precision, still only 17 microseconds per sample. Four, the common thread: estimates were wrong both ways, so test on the board against exact reference outputs, not just whether it runs.");
  const L = [
    ["1", "Per-tensor, not per-channel", "The board's TFLite Micro build needs per-tensor int8 quantisation: converter settings must match the runtime."],
    ["2", "Copy the input every time", "TFLite Micro reuses its input buffer; without a fresh copy, a stale input gets classified."],
    ["3", "Double precision for filters", "32-bit filters put skew at 2.3× its tolerance. Double costs only 17 µs per sample."],
    ["4", "Measure, don't estimate", "Memory estimates were 4–15× too high, and one model that \"fit\" gave wrong answers."],
  ];
  L.forEach((l, i) => {
    const x = 0.6 + (i % 2) * 6.2, y = 1.6 + Math.floor(i / 2) * 2.5;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 5.9, h: 2.25, rectRadius: 0.12, fill: { color: C.background2 }, line: { color: C.background2 }, objectName: "lesson card" });
    tag(s, x + 0.25, y + 0.25, l[0], i === 3 ? C.accent2 : C.accent1);
    s.addText(l[1], { x: x + 0.95, y: y + 0.22, w: 4.7, h: 0.55, fontSize: 18, bold: true, color: C.text1, isTextBox: true, margin: 0, valign: "middle" });
    s.addText(l[2], { x: x + 0.95, y: y + 0.85, w: 4.7, h: 1.25, fontSize: 15, color: C.text1, isTextBox: true, margin: 0, valign: "top" });
  });
  source(s, "Sources: docs/briefs/2026-11-21-feature-parity.md; docs/briefs/2026-11-21-int8-sleep-model.md; reports/model_comparison.md");
}

// 17 Next steps
{
  const s = add("CONTENT", "Wrap-up", "Next: the GRU on the board, then real nights next to the ring",
    "(About 1 minute.) The plan from here, in order. First, the GRU on the board: with the rule it matched the laptop on only 99.5 percent of a held-out night, because the board's 8-bit activations round differently and the GRU carries that through its state; the fix is a floating-point GRU cell or a laptop reference with the same 8-bit arithmetic, and it passes only if the board's stages match the laptop's on at least 99.9 percent of a replayed night. Second, an overnight recording on battery, the biggest remaining piece, because it makes the same-night comparison with the ring possible. Third, the slow-wave rule on the headband: the gain is measured, 1,143, but blinks and slow waves look larger on our forehead lead than on Sleep-EDF's, so the 55 microvolt threshold needs a montage factor from an overnight recording. Fourth, the last candidate model, a network on the raw signal. Fifth, several paired nights with the ring. Sixth, the home hub with dashboards. [Update if any of these started after the demo.]");
  const steps = [["GRU on the board", "Pass: ≥ 99.9 % stage agreement on a replayed night"], ["Overnight recording", "On battery; the biggest remaining piece"], ["Slow-wave rule on the headband", "Gain measured 12-08; needs an overnight montage factor"], ["Raw-EEG network (C4)", "The last model candidate, using PSRAM"], ["Paired nights with the ring", "Headband and Oura, night by night"], ["Home hub", "MQTT, InfluxDB, Grafana in Docker"]];
  s.addShape(pres.shapes.LINE, { x: 1.0, y: 2.35, w: 11.3, h: 0, line: { color: C.accent5, width: 2 }, objectName: "timeline line" });
  steps.forEach((st, i) => {
    const x = 0.6 + i * 2.05;
    tag(s, x + 0.15, 2.1, String(i + 1), i === 0 ? C.accent2 : C.accent1);
    s.addText(st[0], { x, y: 2.85, w: 1.9, h: 0.9, fontSize: 16, bold: true, color: C.text1, isTextBox: true, margin: 0, valign: "top" });
    s.addText(st[1], { x, y: 3.8, w: 1.9, h: 1.4, fontSize: 14, color: C.text1, isTextBox: true, margin: 0, valign: "top" });
  });
  s.addText("Rule kept throughout: firmware and model froze the evening before the demo, with a verified fallback image.", { x: 0.6, y: 5.65, w: 12.1, h: 0.7, fontSize: 16, italic: true, color: C.text2, isTextBox: true, margin: 0 });
  source(s, "Sources: docs/STATUS.md §5; reports/model_comparison.md");
}

// 18 Close
{
  const s = add("SECTION_DARK", "Wrap-up", "Summary",
    "(About 30 seconds, then questions.) To sum up. The whole chain, from raw samples to sleep stages, runs on a headband with about 100 dollars of parts and matches the reference on every epoch of an unseen night. A fair comparison of six models found a small GRU that scores 0.724 and runs correctly on the board. And deep sleep: per-night scaling hid the slow-wave size, and a slow-wave rule cut the per-night error from about 25 to about 12 minutes and runs on the board; on the headband it needs a montage factor from an overnight recording. Thank you. I'm happy to take questions; the glossary at the end defines every technical term.");
  const pts = [["Runs on the headband", "Raw samples to sleep stages on a board of about $100; 100 % match with the laptop on an unseen night."], ["Best model found", "A small GRU: 0.724 macro F1 on 78 people, switched in after the demo."], ["Deep sleep: cause fixed", "Per-night scaling hid slow-wave size; a slow-wave rule cuts the error 25.5 → 12.3 min, on the board."]];
  pts.forEach((p, i) => {
    const x = 0.8 + i * 4.0;
    s.addText(p[0], { x, y: 2.55, w: 3.6, h: 0.6, fontSize: 20, bold: true, color: C.accent2, isTextBox: true, margin: 0 });
    s.addText(p[1], { x, y: 3.2, w: 3.6, h: 1.8, fontSize: 16, color: C.background1, isTextBox: true, margin: 0, valign: "top" });
  });
  s.addText("Thank you · Questions?", { x: 0.8, y: 5.4, w: 11.7, h: 0.8, fontSize: 32, bold: true, color: C.background1, fontFace: "Cambria", isTextBox: true, margin: 0 });
}

// =====================================================================
// Appendix
pres.addSection({ title: "Appendix: glossary" });
{
  const s = add("SECTION_DARK", "Appendix: glossary", "Appendix: glossary of technical terms",
    "Appendix, not presented. Every technical term used in the talk, in plain language, grouped by topic. Each entry gives what the term means and what it means in this project. Hyperparameters, the settings chosen before training, have their own group.");
  s.addText("Every term from the talk, in plain words: what it means, and what it means in this project.", { x: 0.8, y: 2.25, w: 11.7, h: 0.6, fontSize: 18, color: "C9CCF0", isTextBox: true, margin: 0 });
  const half = Math.ceil(GLOSSARY.length / 2);
  GLOSSARY.forEach((g, i) => {
    const col = i < half ? 0 : 1, row = i < half ? i : i - half;
    s.addText(`${String.fromCharCode(65 + i)}.  ${g.group}  (${g.terms.length} terms)`, { x: 0.8 + col * 6.0, y: 3.15 + row * 0.62, w: 5.8, h: 0.5, fontSize: 18, color: C.background1, isTextBox: true, margin: 0, valign: "middle" });
  });
}
const PER = 8;
GLOSSARY.forEach((g, gi) => {
  const letter = String.fromCharCode(65 + gi);
  const pages = Math.ceil(g.terms.length / PER);
  const size = Math.ceil(g.terms.length / pages);
  for (let p = 0; p < pages; p++) {
    const chunk = g.terms.slice(p * size, (p + 1) * size);
    const title = `Glossary ${letter} · ${g.group}` + (pages > 1 ? ` (${p + 1} of ${pages})` : "");
    const s = add("CONTENT", "Appendix: glossary", title,
      `Glossary, ${g.group}: ` + chunk.map(t => t[0]).join("; ") + ". Reference slide, not presented.");
    const hdr = { bold: true, color: "FFFFFF", fill: { color: H.dk1 } };
    const rows = [[{ text: "Term", options: hdr }, { text: "What it means", options: hdr }, { text: "In this project", options: hdr }]];
    chunk.forEach((t, i) => {
      const fill = { color: i % 2 ? "FFFFFF" : "F5F6FB" };
      rows.push([{ text: t[0], options: { bold: true, fill } }, { text: t[1], options: { fill } }, { text: t[2], options: { fill, color: H.dk2 } }]);
    });
    // Rough table height (overestimates); pages whose estimate passes 5.9 in drop to 14 or 13 pt so the table clears the footer.
    const estH = (pt) => 0.4 + chunk.reduce((h, t) => h + Math.max(...[2.75, 5.85, 3.5].map((w, k) => Math.ceil(t[k].length / ((w - 0.2) * 72 / (0.5 * pt))))) * pt * 1.2 / 72 + 0.12, 0);
    const tpt = [15, 14, 13].find(pt => estH(pt) <= 5.9) || 13;
    s.addTable(rows, { x: 0.6, y: 1.45, w: 12.1, colW: [2.75, 5.85, 3.5], fontSize: tpt, color: H.dk1, fontFace: "Calibri", border: { type: "solid", pt: 0.5, color: "D5D8E6" }, valign: "middle", margin: [0.05, 0.1, 0.05, 0.1], autoPage: false });
  }
});

(async () => {
  await pres.writeFile({ fileName: "TinyML_EEG_final_presentation_DRAFT.pptx" });
  await applyTheme("TinyML_EEG_final_presentation_DRAFT.pptx", THEME);
  console.log("done");
})();
