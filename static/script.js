const sid = new URLSearchParams(location.search).get('sid') || 'demo';
const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
const ws = new WebSocket(`${protocol}//${location.host}/ws/${sid}`);

const timerEl = document.getElementById('timer');
const reportEl = document.getElementById('report');
const stimulusEl = document.getElementById('stimulus');
const titleEl = document.getElementById('title');
const imgEl = document.getElementById('exerciseImg');
const startBtn = document.getElementById('startBtn');
const nextBtn = document.getElementById('nextBtn');

let secondsLeft = 20;
let timerId, recorder, chunks = [];
let currentEx = 1;
let currentTaskIndex = 0; // Следим, какое сейчас задание

// База заданий
const texts = {
  1: [
    "Ты вчера был в университете? Что там было?",
    "Какая погода тебе нравится? Почему?",
    "Ты любишь готовить? Что ты умеешь готовить?"
  ],
  2: [
    "Ты пришёл в кафе, но забыл кошелёк. Расскажи, что ты будешь делать.",
    "Твой друг пригласил тебя на день рождения. Расскажи, что ты подаришь и почему.",
    "Ты опоздал на занятие. Объясни, почему."
  ],
  3: [
    "Расскажи, что ты делал в выходные.",
    "А почему ты не пошёл в кино?",
    "Подожди, а ты вообще любишь кино? Почему?"
  ],
  4: [
    "Опишите, что происходит на картинке. Кто эти люди? Какая погода?",
    "Опишите это место. Что здесь происходит? Какое у людей настроение?",
    "Опишите, что вы видите. Кто главный герой этой картинки?"
  ]
};

const images = ["/static/pic1.jpg", "/static/pic2.jpg", "/static/pic3.jpg"];

// Функция отображения задания
function loadTask() {
  titleEl.textContent = `Упражнение ${currentEx}`;
  secondsLeft = (currentEx === 2 || currentEx === 4) ? 40 : 20;
  timerEl.textContent = secondsLeft;
  reportEl.style.display = 'none';
  nextBtn.style.display = 'none'; // Скрываем кнопку "Следующий", пока не ответили

  const taskText = texts[currentEx][currentTaskIndex];
  stimulusEl.textContent = taskText;

  if (currentEx === 4) {
    imgEl.src = images[currentTaskIndex % images.length];
    imgEl.style.display = 'block';
  } else {
    imgEl.style.display = 'none';
  }
}

// Переключение упражнения
function setEx(num) {
  currentEx = num;
  currentTaskIndex = 0;
  loadTask();
}

// Логика записи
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
    startBtn.textContent = "🎤 Запись...";
    
    timerId = setInterval(() => {
      secondsLeft--;
      timerEl.textContent = secondsLeft;
      if (secondsLeft <= 0) {
        clearInterval(timerId);
        recorder.stop();
        startBtn.disabled = false;
        startBtn.textContent = "🎤 Начать ответ";
      }
    }, 1000);
  } catch (e) { alert("Нет доступа к микрофону"); }
};

// Получение отчета
ws.onmessage = (e) => {
  const msg = JSON.parse(e.data);
  if (msg.type === 'report') {
    reportEl.style.display = 'block';
    const m = msg.metrics;
    reportEl.innerHTML = `
      <b>Результат:</b><br>
      Паузы: ${m.total_pause} сек<br>
      Темп: ${m.tempo} слов/мин<br>
      Переключений: ${m.switches}
    `;
    // Показываем кнопку "Следующий вопрос", если задания еще есть
    if (currentTaskIndex < texts[currentEx].length - 1) {
        nextBtn.style.display = 'inline-block';
    }
  }
};

// Кнопка "Следующий вопрос"
nextBtn.onclick = () => {
    currentTaskIndex++;
    loadTask();
};

function blobToBase64(blob) {
  return new Promise(res => {
    const r = new FileReader();
    r.onload = () => res(r.result);
    r.readAsDataURL(blob);
  });
}

// Запуск при загрузке
setEx(1);
