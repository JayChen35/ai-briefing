FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir 'google-cloud-storage>=3,<4'
COPY briefing.py gmail_delivery.py release_watch.py reader.py learning_history.py concepts.json sources.json editor_prompt.txt issue_template.html ./
ENV PYTHONUNBUFFERED=1
USER 10001:10001
ENTRYPOINT ["python", "/app/briefing.py"]
