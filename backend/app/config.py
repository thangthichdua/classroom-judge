from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "postgresql+psycopg://do_an:do_an@localhost:5432/do_an_2"
    # CSDL riêng cho pytest: mỗi test xóa sạch dữ liệu nên không dùng chung với database_url
    test_database_url: str = "postgresql+psycopg://do_an:do_an@localhost:5432/do_an_2_test"
    jwt_secret: str  # bắt buộc: đặt trong .env, không có giá trị mặc định
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    # tắt khi chạy thử bằng http://localhost; luôn bật khi triển khai thật
    cookie_secure: bool = True


settings = Settings()
