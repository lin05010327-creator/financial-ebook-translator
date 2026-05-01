# 金融电子书翻译网站：云端部署版

这是一个可以部署到 Render 的 MVP 版本。

部署完成后，你会得到一个网址。打开网址后可以：

- 上传 PDF / EPUB / TXT
- 文字型 PDF 自动提取文字
- 扫描图片 PDF 自动 OCR
- 调用 OpenAI 翻译成中文
- 在线预览
- 下载 HTML / TXT 中文译文

## 你需要准备

1. OpenAI API Key
2. GitHub 账号
3. Render 账号

不要把 API Key 写进代码，也不要发给别人。

## Render 环境变量

部署时需要填写：

- OPENAI_API_KEY：你的 OpenAI API Key
- ACCESS_PASSWORD：你自己设置的网站访问密码
- OPENAI_MODEL：gpt-4.1-mini
- OCR_PROVIDER：auto
- MAX_FILE_MB：200
- MAX_OCR_PAGES：80
- MAX_TRANSLATION_CHARS_PER_BATCH：6000
- DATA_DIR：/var/data

## Render 命令

Build Command：

pip install -r requirements.txt

Start Command：

uvicorn app.main:app --host 0.0.0.0 --port $PORT

Health Check Path：

/health

## 注意

第一版适合你自己使用。不要把网址公开给别人，否则别人可能上传文件消耗你的 OpenAI 费用。

扫描 PDF 会比较慢，也会比较花 API 费用。建议先用 5-10 页小文件测试。
