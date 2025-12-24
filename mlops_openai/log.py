#삭제 예정 임의 log 생성
# ==== [app.log 임의 생성 로직] ==============================================
import os
from datetime import datetime
import random

# 로그 파일 이름까지 포함해서 정확히 지정
LOG_PATH = r"C:\workspace\mlops_openai\app.log"

# logs 폴더가 없으면 생성
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)

# 랜덤 RMSE값 10개 정도 생성
log_lines = []
for i in range(10):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rmse_value = round(random.uniform(2.0, 15.0), 3)
    line = f"{now} - INFO - [LSTM Evaluation] Root Mean Squared Error (RMSE): {rmse_value}"
    log_lines.append(line)

# 파일로 저장
with open(LOG_PATH, "w", encoding="utf-8") as f:
    f.write("\n".join(log_lines))

print(f"✅ app.log 생성 완료: {LOG_PATH}")
