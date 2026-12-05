# Лабораторная работа № 3

Вариант 10. Приложение рисует на загруженном изображении вертикальный или горизонтальный крест заданного цвета и строит графики распределения RGB до и после обработки. Перед обработкой сервер проверяет одноразовый код с картинки. Дополнительно можно распознать рукописную цифру.

[Открыть веб-приложение](https://lab3-image-cross-20yf.onrender.com/)

## Запуск

Нужен Python 3.12. Склонируйте репозиторий и создайте виртуальное окружение.

```bash
git clone https://github.com/wussne/lab3.git
cd lab3
python -m venv .venv
```

Активация в Windows PowerShell.

```powershell
.venv\Scripts\Activate.ps1
```

Активация в Linux и macOS.

```bash
source .venv/bin/activate
```

```bash
python -m pip install -r requirements.txt
python -m uvicorn app:app
```

Откройте [http://127.0.0.1:8000](http://127.0.0.1:8000). Выберите файл, ориентацию и цвет, введите код и нажмите «Обработать». Для проверки подойдут `examples/china.jpg` и `examples/digit-7.png`. Для второго файла включите распознавание.

В `.env.example` указаны настройки со значениями по умолчанию. Чтобы изменить их, скопируйте файл в `.env` и запустите `python -m uvicorn app:app --env-file .env`. CAPTCHA хранится в памяти процесса, поэтому приложение запускается с одним воркером.

## Тестирование

```bash
python -m pip install -r requirements.txt httpx==0.28.1
python -m unittest discover -s tests -v
```

GitHub Actions выполняет эту проверку при отправке коммита и в pull request. Файл `render.yaml` описывает бесплатный Web Service. Настройка `autoDeployTrigger: checksPass` связывает автоматическое развертывание с успешными проверками ветки `main`.

## Развёртывание на Render

Отправьте изменения в ветку `main` и дождитесь успешной проверки в Actions. В [панели Render](https://dashboard.render.com/) создайте Blueprint из подключённого GitHub-репозитория. Render прочитает `render.yaml` и запустит приложение на порту из переменной `PORT`. После развёртывания откройте выданный Render адрес и запросите путь `/health`. Ожидаемый ответ `{"status":"ok"}`.

## Обучение классификатора

Приложение уже содержит веса в `models/digits.npz`. Для повторного обучения выполните команды.

```bash
python -m pip install -r requirements-dev.txt
python tools/train_digits.py
```

Сеть с одним скрытым слоем обучается на наборе `load_digits` и распознаёт одну цифру от 0 до 9. Для работы сайта scikit-learn не требуется.

Фотография `examples/china.jpg` взята из примеров scikit-learn. Автор danielbuechele. [Оригинал](https://www.flickr.com/photos/danielbuechele/6061409035/), лицензия [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/).
