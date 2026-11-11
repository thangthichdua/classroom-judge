from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://do_an:do_an@localhost:5432/do_an_2"
    # CSDL riêng cho pytest: mỗi test xóa sạch dữ liệu nên không dùng chung với database_url
    test_database_url: str = "postgresql+psycopg://do_an:do_an@localhost:5432/do_an_2_test"
    jwt_secret: str  # bắt buộc: đặt trong .env, không có giá trị mặc định
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    # tắt khi chạy thử bằng http://localhost; luôn bật khi triển khai thật
    cookie_secure: bool = True

    # Tuần 8: hàng đợi chấm và kho test case. Mỗi dịch vụ một tài khoản riêng (api / judge), sinh bằng scripts.dev_secrets
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint: str = "http://localhost:8333"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_bucket: str = "judge-tests"
    submit_interval_s: int = 30  # mỗi sinh viên nộp bài lập trình tối đa 1 lần / 30 giây (tuần 4)

    # Judge Worker: tài khoản quyền tối thiểu (tuần 6, Mục 3.4); trên máy ảo Judge chỉ cần các dòng này
    judge_database_url: str = ""
    judge_redis_url: str = ""
    judge_s3_access_key: str = ""
    judge_s3_secret_key: str = ""


settings = Settings()
