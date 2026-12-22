const $ = id => document.getElementById(id);
const sleep = ms => new Promise(r => setTimeout(r, ms));
$("go").onclick = async () => {
  $("go").disabled = true;
  $("out").hidden = $("err").hidden = true;
  $("wait").hidden = false;
  const steps = ["جاري الاتصال…", "جاري إنشاء الحساب…", "جاري ضبط كلمة السر…", "اللمسات الأخيرة…"];
  for (let i = 0; i <= 100; i++) {           // حوالي 9 ثوانٍ
    $("bar").value = i;
    $("step").textContent = steps[Math.min(3, Math.floor(i / 25))];
    await sleep(90);
  }
  try {
    const res = await fetch("/gmail/create", { method: "POST", headers: { "X-CSRF": $("go").dataset.csrf } });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    $("email").value = data.email;
    $("pass").value = data.password;
    $("out").hidden = false;
  } catch (e) {
    $("err").textContent = e.message || "تعذر الاتصال، حاول مرة ثانية";
    $("err").hidden = false;
  }
  $("wait").hidden = true;
  $("go").disabled = false;
};
$("copy").onclick = async () => {
  await navigator.clipboard.writeText($("email").value + "\n" + $("pass").value);
  $("copy").textContent = "تم النسخ";
};
