FROM python:3.12-slim
WORKDIR /app
COPY src/ /app/src/
COPY templates/ /app/templates/
EXPOSE 8888
EXPOSE 8000
EXPOSE 5000/udp
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src
CMD ["python", "src/main.py"]
