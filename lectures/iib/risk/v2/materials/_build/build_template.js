// Шаблон фінального завдання «Паспорт ризиків» (.pptx) для курсу «Ризик-менеджмент», МІБ.
// Запуск (з цієї папки):  npm i pptxgenjs@3  (один раз, будь-де; або NODE_PATH на node_modules)
//                         node build_template.js
// Результат: ../final-template.pptx
const path = require("path");
const pptxgen = require("pptxgenjs");

const OUT = path.join(__dirname, "..", "final-template.pptx");
const LOGO = path.join(__dirname, "..", "..", "..", "img", "iib.jpg");   // 800×253

// ------------------------------------------------------------------ тема
const NAVY = "1F3864", PALE = "EEF2F8", GREY = "7F7F7F", INK = "1A1A1A", GOLD = "BF9000";
const ZONE = { low: "C6EFCE", mid: "FFEB9C", high: "F8CBAD", crit: "FF8B8B" };
const THEME = {
  name: "Паспорт ризиків",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: INK, lt1: "FFFFFF", dk2: NAVY, lt2: PALE,
    accent1: NAVY, accent2: "C00000", accent3: GOLD, accent4: "548235", accent5: "8FAADC", accent6: GREY,
    hlink: "447099", folHlink: "6A5ACD",
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";            // 13.33 × 7.5 in
pres.title = "Паспорт ризиків — шаблон";
pres.author = "Ризик-менеджмент, МІБ";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

const W = 13.333, M = 0.6;
// сірий курсив = підказка, яку треба замінити; щоразу новий об'єкт, бо pptxgenjs змінює параметри на місці
const HINT_ = () => ({ italic: true, color: C.accent6 });

// ------------------------------------------------------------------ макети
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: "FFFFFF" },
  margin: [0.4, 0.6, 0.7, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.35, w: W - 2 * M, h: 0.85,
                                fontSize: 30, bold: true, color: C.text2, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "Паспорт ризиків · Ризик-менеджмент, МІБ",
              options: { x: M, y: 7.0, w: 7, h: 0.3, fontSize: 10, color: C.accent6, margin: 0 } } },
    { image: { x: W - M - 0.95, y: 6.93, w: 0.95, h: 0.95 * 253 / 800, path: LOGO } },
  ],
  slideNumber: { x: W - M - 1.6, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: GREY, align: "right" },
});
pres.defineSlideMaster({
  title: "DARK",
  background: { color: NAVY },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.45, w: W - 2 * M, h: 0.9,
                                fontSize: 32, bold: true, color: C.background1, align: "left", valign: "middle", margin: 0 }, text: "" } },
  ],
});

// ------------------------------------------------------------------ допоміжне
const tb = (slide, text, o) => slide.addText(text, Object.assign({ isTextBox: true, fontSize: 14, color: C.text1, valign: "top", margin: 0.05 }, o));
const card = (slide, x, y, w, h, name) =>
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: C.background2 }, line: { color: C.background2 }, objectName: name });
const subtitle = (slide, text) => tb(slide, [{ text, options: HINT_() }], { x: M, y: 1.18, w: W - 2 * M, h: 0.4, fontSize: 14 });
const badge = (slide, x, y, n) => {
  slide.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color: C.accent1 }, line: { color: C.accent1 } });
  slide.addText(String(n), { isTextBox: true, x, y, w: 0.5, h: 0.5, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle", margin: 0 });
};

// ================================================================== 0. Інструкція
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addText("Як користуватися шаблоном", { placeholder: "title" });
  tb(s, [
    { text: "Заповніть 7 слайдів: замініть сірий курсив своїм текстом, числами й графіками.", options: { bullet: true, breakLine: true } },
    { text: "Аудиторія — рада директорів: одна думка на слайд, усе читається за 5 хвилин.", options: { bullet: true, breakLine: true } },
    { text: "Числа беріть із вашої робочої книги template.xlsx і додайте її до здачі.", options: { bullet: true, breakLine: true } },
    { text: "Конфіденційні цифри можна змінити, зберігши пропорції.", options: { bullet: true, breakLine: true } },
    { text: "Що оцінюємо — у файлі final-rubric.pdf.", options: { bullet: true, breakLine: true } },
    { text: "Назва файлу: Команда_Компанія_паспорт-ризиків.pptx", options: { bullet: true, breakLine: true } },
    { text: "Перед здачею видаліть цей слайд.", options: { bullet: true, bold: true } },
  ], { x: M, y: 1.6, w: 6.2, h: 4.6, fontSize: 18, color: C.background1, paraSpaceAfter: 10 });

  const steps = [
    ["Компанія і рішення", "0_Дані"], ["Апетит до ризику", "6_Рішення, блок А"], ["Карта топ-ризиків", "1_Реєстр"],
    ["Кількісна оцінка", "5_Монте-Карло, 3_Чутливість"], ["Варіанти реагування", "6_Рішення, блоки Б–В"],
    ["Рекомендація", "висновок з усього"], ["KRI і моніторинг", "6_Рішення, блок Г"],
  ];
  steps.forEach(([name, sheet], i) => {
    const y = 1.6 + i * 0.68;
    s.addShape(pres.shapes.OVAL, { x: 7.3, y, w: 0.46, h: 0.46, fill: { color: C.background1 }, line: { color: C.background1 } });
    s.addText(String(i + 1), { isTextBox: true, x: 7.3, y, w: 0.46, h: 0.46, fontSize: 15, bold: true, color: C.text2, align: "center", valign: "middle", margin: 0 });
    tb(s, [{ text: name, options: { bold: true, breakLine: true } }, { text: sheet, options: { fontSize: 12, color: "C9D3E6" } }],
       { x: 7.95, y: y - 0.06, w: 4.8, h: 0.62, fontSize: 16, color: C.background1, margin: 0 });
  });
  s.addNotes("Слайд-інструкція. Перед здачею видаліть його.");
}

// ================================================================== 1. Компанія і рішення
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText([{ text: "[Компанія]: [рішення одним питанням]", options: HINT_() }], { placeholder: "title" });
  subtitle(s, "Наприклад: «Ясенка»: чи брати річний експортний контракт з Hemvist на €2,2 млн?");

  const blocks = [
    ["Компанія", "Галузь, масштаб, ринки, ключові клієнти — 2–3 рядки."],
    ["Рішення", "Що саме вирішуємо: обсяг, строк, ціна чи інвестиція. До коли треба вирішити."],
    ["Навіщо", "Яку стратегічну мету це рішення наближає. Що буде, якщо не діяти."],
  ];
  blocks.forEach(([h, t], i) => {
    const y = 1.8 + i * 1.6;
    badge(s, M, y, i + 1);
    tb(s, [{ text: h, options: { bold: true, fontSize: 20, color: C.text2, breakLine: true } },
           { text: t, options: HINT_() }], { x: M + 0.7, y: y - 0.05, w: 6.1, h: 1.4, fontSize: 16 });
  });

  const stats = [["… млн грн", "Виручка компанії за рік"], ["… млн грн", "EBITDA — основа шкал впливу"], ["… млн грн", "Розмір рішення: виручка або інвестиція"]];
  stats.forEach(([v, l], i) => {
    const y = 1.8 + i * 1.6;
    card(s, 7.9, y, 4.83, 1.35, `stat-${i + 1}`);
    tb(s, [{ text: v, options: { fontSize: 36, bold: true, color: C.text2, breakLine: true } },
           { text: l, options: { fontSize: 14, color: C.accent6 } }], { x: 8.15, y: y + 0.12, w: 4.4, h: 1.15, margin: 0 });
  });
  s.addNotes("Критерій «Рішення і контекст». Заголовок — саме рішення, а не назва компанії. EBITDA потрібна, щоб рада бачила масштаб усіх подальших сум.");
}

// ================================================================== 2. Апетит до ризику
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Апетит до ризику: що рада готова прийняти", { placeholder: "title" });
  subtitle(s, "Кожне правило — число, яке рада може затвердити. Рішення приймаємо, лише якщо виконуються всі.");

  const rules = [
    ["Прибуток", "Ймовірність збитку ≤ …%", "Захищає результат рішення."],
    ["Гроші", "P5 резерву ліквідності ≥ … млн", "Захищає від зупинки через брак грошей."],
    ["Виживання", "P1 прибутку ≥ –… млн", "Захищає компанію в «рідкий» поганий рік."],
  ];
  const cw = (W - 2 * M - 2 * 0.4) / 3;
  rules.forEach(([h, rule, why], i) => {
    const x = M + i * (cw + 0.4), y = 1.85;
    card(s, x, y, cw, 4.6, `rule-${i + 1}`);
    badge(s, x + 0.3, y + 0.3, i + 1);
    tb(s, h, { x: x + 0.95, y: y + 0.33, w: cw - 1.2, h: 0.45, fontSize: 20, bold: true, color: C.text2, margin: 0 });
    tb(s, [{ text: rule, options: { bold: true } }], { x: x + 0.3, y: y + 1.05, w: cw - 0.6, h: 1.0, fontSize: 22, color: C.text1, margin: 0 });
    tb(s, [{ text: why, options: { breakLine: true } },
           { text: "Чому саме такий поріг: …", options: HINT_() }], { x: x + 0.3, y: y + 2.2, w: cw - 0.6, h: 2.2, fontSize: 15, margin: 0 });
  });
  s.addNotes("Критерій «Апетит і реагування». Можна взяти інші правила, ніж у кейсі, але кожне має бути числом і мати пояснення, чому поріг саме такий.");
}

// ================================================================== 3. Карта топ-ризиків
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Карта ризиків: що може піти не так", { placeholder: "title" });
  subtitle(s, "Впишіть ID ризиків у клітинки (бали з аркуша 1_Реєстр). Можливості позначайте O01, O02…");

  const gx = 1.35, gy = 1.85, cwid = 0.9, chgt = 0.78;
  for (let imp = 5; imp >= 1; imp--) {
    for (let p = 1; p <= 5; p++) {
      const sc = p * imp;
      const z = sc >= 15 ? "crit" : sc >= 10 ? "high" : sc >= 5 ? "mid" : "low";
      s.addShape(pres.shapes.RECTANGLE, { x: gx + (p - 1) * cwid, y: gy + (5 - imp) * chgt, w: cwid, h: chgt,
        fill: { color: ZONE[z] }, line: { color: "FFFFFF", width: 1.5 }, objectName: `cell-P${p}-I${imp}` });
    }
    tb(s, String(imp), { x: gx - 0.4, y: gy + (5 - imp) * chgt, w: 0.35, h: chgt, fontSize: 14, color: C.accent6, align: "right", valign: "middle", margin: 0 });
  }
  for (let p = 1; p <= 5; p++) tb(s, String(p), { x: gx + (p - 1) * cwid, y: gy + 5 * chgt + 0.05, w: cwid, h: 0.3, fontSize: 14, color: C.accent6, align: "center", margin: 0 });
  tb(s, "Ймовірність →", { x: gx, y: gy + 5 * chgt + 0.38, w: 5 * cwid, h: 0.3, fontSize: 13, color: C.accent6, align: "center", margin: 0 });
  tb(s, "Вплив →", { x: 0.25, y: gy + 2 * chgt, w: 0.7, h: 0.8, fontSize: 13, color: C.accent6, rotate: 270, align: "center", valign: "middle", margin: 0 });
  tb(s, [{ text: "R01", options: { bold: true, color: C.text2 } }], { x: gx + 3 * cwid, y: gy + 2 * chgt, w: cwid, h: chgt, fontSize: 14, align: "center", valign: "middle", margin: 0 });

  const rows = [
    [{ text: "ID", options: { bold: true } }, { text: "Причина → подія → наслідок", options: { bold: true } }, { text: "Власник", options: { bold: true } }, { text: "Рейтинг", options: { bold: true } }],
    [{ text: "R01", options: HINT_() }, { text: "Удари по енергосистемі → цех стоїть 4+ год/добу 3+ тижні → зірвані поставки, штрафи", options: HINT_() }, { text: "Дир. з виробництва", options: HINT_() }, { text: "12", options: HINT_() }],
    ["", "", "", ""], ["", "", "", ""], ["", "", "", ""], ["", "", "", ""],
  ];
  s.addTable(rows, { x: 6.35, y: 1.85, w: 6.38, colW: [0.6, 3.68, 1.3, 0.8], fontSize: 12, color: C.text1,
    border: { type: "solid", pt: 0.75, color: "BFBFBF" }, fill: { color: "FFFFFF" }, rowH: 0.62, valign: "middle", margin: 0.05 });
  tb(s, [{ text: "Чого не видно на карті: ", options: { bold: true, color: C.text2 } },
         { text: "ризики для ліквідності, рідкісні катастрофи, ризики, що приходять разом.", options: HINT_() }],
     { x: 6.35, y: 5.75, w: 6.38, h: 0.8, fontSize: 14 });
  s.addNotes("Критерій «Ідентифікація та якісна оцінка». Ризик — подія з причиною і наслідком, а не категорія («валютний ризик»). У кожного — власник. Шкали прив'язані до EBITDA вашої компанії.");
}

// ================================================================== 4. Кількісна оцінка
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Скільки ми ризикуємо: [головний висновок]", { placeholder: "title" });
  subtitle(s, "Монте-Карло для 1–2 ключових ризиків або для всього рішення: 2 000 сценаріїв з робочої книги.");

  s.addShape(pres.shapes.RECTANGLE, { x: M, y: 1.85, w: 6.6, h: 3.9, fill: { color: "FFFFFF" }, line: { color: GREY, width: 1, dashType: "dash" }, objectName: "chart-slot" });
  tb(s, [{ text: "Вставте гістограму прибутку з аркуша 5_Монте-Карло (або свою) і позначте на ній середнє та P5", options: HINT_() }],
     { x: M + 0.5, y: 3.4, w: 5.6, h: 0.9, fontSize: 15, align: "center", valign: "middle" });

  const stats = [["…", "Середній прибуток, млн грн"], ["…%", "Ймовірність збитку"], ["…", "EaR: середнє − P5, млн грн"], ["…", "CFaR: P5 резерву ліквідності, млн грн"]];
  stats.forEach(([v, l], i) => {
    const x = 7.6 + (i % 2) * 2.62, y = 1.85 + Math.floor(i / 2) * 2.0;
    card(s, x, y, 2.5, 1.85, `kpi-${i + 1}`);
    tb(s, [{ text: v, options: { fontSize: 34, bold: true, color: C.text2, breakLine: true } },
           { text: l, options: { fontSize: 13, color: C.accent6 } }], { x: x + 0.2, y: y + 0.2, w: 2.15, h: 1.5, margin: 0 });
  });
  tb(s, [{ text: "Ключові припущення: ", options: { bold: true, color: C.text2 } },
         { text: "2–3 змінні з трьома оцінками і джерелом кожної; що важить найбільше (торнадо); у чому ви найменше впевнені.", options: HINT_() }],
     { x: M, y: 5.95, w: W - 2 * M, h: 0.8, fontSize: 14 });
  s.addNotes("Критерій «Кількісна оцінка». Важливіше за точність — прозорість: звідки кожна оцінка, чому діапазон саме такий, що модель не враховує.");
}

// ================================================================== 5. Варіанти реагування
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Варіанти реагування: що дає кожен захід", { placeholder: "title" });
  subtitle(s, "Усі варіанти — на тих самих сценаріях (аркуш 6_Рішення). Позначте, які правила апетиту виконано.");

  const H = (t) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: NAVY } } });
  const hint = (t) => ({ text: t, options: HINT_() });
  const rows = [
    [H("Варіант"), H("Стратегія"), H("Вартість, млн"), H("Середній прибуток"), H("Ймовірність збитку"), H("P5 ліквідності"), H("P1 прибутку"), H("Апетит")],
    ["Без заходів", "прийняти", "0", hint("…"), hint("…"), hint("…"), hint("…"), hint("✗ ✗ ✗")],
    [hint("Захід 1"), hint("зменшити"), hint("…"), hint("…"), hint("…"), hint("…"), hint("…"), hint("✓ ✗ ✗")],
    [hint("Захід 2"), hint("передати"), hint("…"), hint("…"), hint("…"), hint("…"), hint("…"), hint("")],
    [hint("Захід 3"), hint(""), hint(""), hint(""), hint(""), hint(""), hint(""), hint("")],
    [{ text: "Обраний пакет", options: { bold: true } }, hint("…"), hint("…"), hint("…"), hint("…"), hint("…"), hint("…"), hint("✓ ✓ ✓")],
  ];
  s.addTable(rows, { x: M, y: 1.85, w: W - 2 * M, colW: [2.3, 1.45, 1.3, 1.45, 1.45, 1.45, 1.3, 1.43], fontSize: 13, color: C.text1,
    border: { type: "solid", pt: 0.75, color: "BFBFBF" }, rowH: 0.5, valign: "middle", align: "center", margin: 0.05 });
  tb(s, [{ text: "Чому саме цей пакет: ", options: { bold: true, color: C.text2 } },
         { text: "що він виправляє, скільки коштує, від яких заходів ви свідомо відмовилися і чому.", options: HINT_() }],
     { x: M, y: 5.25, w: W - 2 * M, h: 1.2, fontSize: 15 });
  s.addNotes("Критерій «Апетит і реагування». Мета — не мінімальний ризик, а ризик у межах апетиту за найменшу ціну. Покажіть хоча б один захід, від якого ви відмовилися, і чому.");
}

// ================================================================== 6. Рекомендація
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Рекомендація раді", { placeholder: "title" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: M, y: 1.45, w: W - 2 * M, h: 1.35, rectRadius: 0.08, fill: { color: C.accent1 }, line: { color: C.accent1 }, objectName: "headline" });
  tb(s, [{ text: "Рекомендуємо: ", options: { bold: true } },
         { text: "[брати / не брати / брати за умови …] — одним реченням, з головним числом", options: { italic: true, color: "C9D3E6" } }],
     { x: M + 0.35, y: 1.6, w: W - 2 * M - 0.7, h: 1.05, fontSize: 22, color: C.background1, valign: "middle", margin: 0 });

  const colW = (W - 2 * M - 0.4) / 2;
  [["Чому", ["Які правила апетиту виконано і з яким запасом", "Що дає рішення: середній прибуток, стратегічна цінність", "Скільки коштують заходи"]],
   ["Що лишається незахищеним", ["Ризики, які ми свідомо приймаємо", "Обмеження моделі: кореляції, припущення", "Стратегічні ризики, що потребують рішень, а не заходів"]]]
    .forEach(([h, items], i) => {
      const x = M + i * (colW + 0.4);
      card(s, x, 3.05, colW, 2.75, `col-${i + 1}`);
      tb(s, h, { x: x + 0.3, y: 3.2, w: colW - 0.6, h: 0.45, fontSize: 20, bold: true, color: C.text2, margin: 0 });
      tb(s, items.map((t, k) => ({ text: t, options: Object.assign({ bullet: true }, HINT_(), k < items.length - 1 ? { breakLine: true } : {}) })),
         { x: x + 0.3, y: 3.75, w: colW - 0.6, h: 1.95, fontSize: 15, paraSpaceAfter: 6, margin: 0 });
    });
  tb(s, [{ text: "Що просимо в ради: ", options: { bold: true, color: C.text2 } },
         { text: "затвердити рішення, бюджет заходів, правила апетиту, повноваження власникам ризиків.", options: HINT_() }],
     { x: M, y: 6.0, w: W - 2 * M, h: 0.6, fontSize: 15 });
  s.addNotes("Критерій «Моніторинг і комунікація». Рекомендація читається без решти презентації. Чесно назвіть те, що лишається незахищеним, — це сильна, а не слабка сторона.");
}

// ================================================================== 7. KRI
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("KRI: як ми дізнаємося вчасно", { placeholder: "title" });
  subtitle(s, "3–5 випереджальних індикаторів. Дії на порогах погоджуємо заздалегідь.");

  const H = (t) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: NAVY } } });
  const hint = (t) => ({ text: t, options: HINT_() });
  const rows = [
    [H("KRI"), H("Ризик"), H("Зараз"), H("Поріг «увага»"), H("Поріг «дія»"), H("Власник"), H("Дія при порозі «дія»")],
    [hint("Курс EUR/UAH (НБУ)"), hint("B01"), hint("48,99"), hint("< 48,0"), hint("< 47,0"), hint("Фін. директор"), hint("Збільшити частку форварду")],
    ["", "", "", "", "", "", ""], ["", "", "", "", "", "", ""], ["", "", "", "", "", "", ""], ["", "", "", "", "", "", ""],
  ];
  s.addTable(rows, { x: M, y: 1.85, w: W - 2 * M, colW: [2.6, 0.9, 1.1, 1.4, 1.4, 1.8, 2.93], fontSize: 13, color: C.text1,
    border: { type: "solid", pt: 0.75, color: "BFBFBF" }, rowH: 0.55, valign: "middle", margin: 0.06 });
  tb(s, [{ text: "Як часто переглядаємо і хто звітує раді: ", options: { bold: true, color: C.text2 } },
         { text: "щотижня / щомісяця; хто збирає дані; коли переглядаємо реєстр і модель.", options: HINT_() }],
     { x: M, y: 5.6, w: W - 2 * M, h: 0.9, fontSize: 15 });
  s.addNotes("Критерій «Моніторинг і комунікація». KRI має сигналізувати до події, мати два пороги, власника і заздалегідь погоджену дію.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");
  await applyTheme(OUT, THEME);
  console.log("saved", OUT);
})();
