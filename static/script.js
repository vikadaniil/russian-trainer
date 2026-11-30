const sid = new URLSearchParams(location.search).get('sid') || 'demo';
const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const ws = new WebSocket(`${protocol}//${location.host}/ws/${sid}`);

const timerEl = document.getElementById('timer');
const reportEl = document.getElementById('report');
const stimulusEl = document.getElementById('stimulus');
const titleEl = document.getElementById('title');
const imgEl = document.getElementById('exerciseImg');
const startBtn = document.getElementById('startBtn');

let secondsLeft = 20;
let timerId, recorder, chunks = [];
let currentEx = 1;

const texts = {
  1: "Ты вчера был в университете? Что там было?",
  2: "Ты пришёл в кафе, но забыл кошелёк. Расскажи, что ты будешь делать.",
  3: "Расскажи, что ты делал в выходные.",
  4: "Опишите, что происходит на картинке. Кто эти люди? Какая погода?"
};

const images = ["/static/pic1.jpg", "/static/pic2.jpg", "/static/pic3.jpg"];

function setEx(num) {
  currentEx = num;
  titleEl.textContent = `Упражнение ${num}`;
  secondsLeft = (num === 2 || num === 4) ? 40 : 20;
  timerEl.textContent = secondsLeft;
  reportEl.style.display = 'none';
  stimulusEl.textContent = texts[num];
  
  if (num === 4) {
    imgEl.src = images[Math.floor(Math.random() * images.length)];
    imgEl.style.display = 'block';
  } else {
    imgEl.style.display = 'none';
  }
}

startBtn.onclick = async () => {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio: true});
    recorder = new MediaRecorder(stream);
    chunks = [];
    recorder.ondataavailable = e => chunks.push(e.data);
    recorder.onstop = async () => {
      const blob = new Blob(chunks, {type: 'audio/webm'});
      const b64 = await blobToBase64(blob);
      ws.send(JSON.stringify({type: 'answer', audio_b64: b64, duration: secondsLeft}));
    };
    recorder.start();
    startBtn.disabled = true;
    timerId = setInterval(() => {
      secondsLeft--;
      timerEl.textContent = secondsLeft;
      if (secondsLeft <= 0) {
        clearInterval(timerId);
        recorder.stop();
        startBtn.disabled = false;
      }
    }, 1000);
  } catch (e) { alert("Нет доступа к микрофону"); }
};

ws.onmessage = (e) => {
  const msg = JSON.parse(e.data);
  if (msg.type === 'report') {
    reportEl.style.display = 'block';
    reportEl.innerHTML = `<b>Отчёт:</b>
Паузы: ${msg.metrics.total_pause} сек
Темп: ${msg.metrics.tempo} слов/мин`;
  }
};

function blobToBase64(blob) {
  return new Promise(res => {
    const r = new FileReader();
    r.onload = () => res(r.result);
    r.readAsDataURL(blob);
  });
}

setEx(1);
