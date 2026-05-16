import pytest
from starlette.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_400_BAD_REQUEST,
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
    HTTP_404_NOT_FOUND,
    HTTP_422_UNPROCESSABLE_ENTITY,
)
pytestmark = pytest.mark.asyncio
from fastapi import FastAPI
from httpx import AsyncClient
from app.models.domain.users import UserInDB

login_json = {
    "user": {
        "email": "test@test.com",
        "password": "password",
    }
}

async def test_success(
        app: FastAPI,
        authorized_client: AsyncClient,
) -> None:
    # 第1步：发请求
    response = await authorized_client.get(app.url_path_for("users:get-current-user"))  # 填 URL
    # 第2步：断言状态码
    assert response.status_code == 200  # 填状态码
    # 第3步：断言返回数据
    data = response.json()
    assert data["user"]["username"] == "username"  # 填一个断言，比如检查返回的用户名
    assert data["user"]["email"] == "test@test.com"

async def test_failure(
        app: FastAPI,
        client) -> None:
    response = await client.get(app.url_path_for("users:get-current-user"))
    assert response.status_code == HTTP_403_FORBIDDEN

    data = response.json()
    assert "errors" in data


async def test_login_success(
        app: FastAPI,
        client: AsyncClient,
        test_user: UserInDB,
        ) -> None:
    response = await client.post(app.url_path_for("auth:login"), json=login_json)
    print(response.json())
    assert response.status_code == HTTP_200_OK, response.json()
    data = response.json()
    assert data["user"]["token"]

@pytest.mark.parametrize("email, password", [("wrong@test.com", "password"),("test@test.com", "wrong")])
async def test_login_failure(
          app: FastAPI,
          client: AsyncClient,
          test_user: UserInDB,
          email: str,
          password: str,
          ) -> None:
    response = await client.post(app.url_path_for("auth:login"), json={"user": {"email":email, "password": password}})
    assert response.status_code == HTTP_400_BAD_REQUEST

