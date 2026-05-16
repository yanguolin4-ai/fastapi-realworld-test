from multiprocessing.pool import Pool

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
from httpx import ASGITransport
from app.db.repositories.users import UsersRepository
from app.models.domain.articles import Article
from app.services import jwt
from app.db.repositories.articles import ArticlesRepository


# ┌───────────┬────────────────────┬────────────┐
# │ 测试类型     │     你写的测试       │  验证什么  │
# ├───────────┼────────────────────┼────────────┤
# │ 正向  CRUD │ 创建文章、获取列表     │ 功能正常   │
# ├───────────┼────────────────────┼────────────┤
# │ 权限控制     │ 非作者不能更新       │ 安全性     │
# ├───────────┼────────────────────┼────────────┤
# │ 删除验证    │ 删除后查数据库         │ 数据一致性 │
# ├───────────┼────────────────────┼────────────┤








# │ 正向  CRUD │ 创建文章、获取列表     │ 功能正常   │
async def test_create_article(
        app: FastAPI,
        authorized_client: AsyncClient
        ) -> None:
    response = await authorized_client.post(app.url_path_for("articles:create-article"),json={"article":{"title": "嘻嘻", "description": "aaa", "body": "haha"}})
    assert response.status_code == HTTP_201_CREATED
    data = response.json()
    assert data["article"]["title"] == "嘻嘻"
    assert data["article"]["slug"] == "xi-xi"  # 标题自动生成的 slug
    assert data["article"]["author"]["username"] == "username"
async def test_list_articles(
        app: FastAPI,
        client: AsyncClient,
        test_article) -> None:
    response = await client.get(app.url_path_for("articles:list-articles"))
    assert response.status_code == HTTP_200_OK
    data=response.json()
    assert data["articlesCount"] >= 1


# │ 权限控制     │ 非作者不能更新       │ 安全性     │

async def test_non_author_cannot_create_article(
        app: FastAPI,
        client: AsyncClient,
        test_article: Article, #这里会自动创建一个用于测试的文章，标注为 test-slug
        pool: Pool
)->None:
    async with pool.acquire() as conn:
        other_user = await UsersRepository(conn).create_user(
            email="other@test.com", password="password", username="other"
        )
    other_token = jwt.create_access_token_for_user(other_user,"secret-key-for-testing-only-12345678")
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
        headers=
        {"Content-Type": "application/json",
        "Authorization": f"Bearer {other_token}"},
    ) as other_client:
        response = await other_client.put(
            app.url_path_for("articles:update-article",slug="test-slug"),
            json={"article": {"title": "我要改别人的文章"}},
        )
        assert response.status_code == HTTP_403_FORBIDDEN


# │ 删除验证    │ 删除后查数据库         │ 数据一致性 │
async def test_author_can_delete_article(
          app: FastAPI,
          authorized_client: AsyncClient,
          test_article: Article,
          pool: Pool,
  ) -> None:
    response = await authorized_client.delete(app.url_path_for("articles:delete-article",slug="test-slug"))
    assert response.status_code == HTTP_204_NO_CONTENT

    async with pool.acquire() as conn:
        repo = ArticlesRepository(conn)
        try:
            await repo.get_article_by_slug(slug="test-slug")
            assert False, "文章应该已经被删除了"  # 如果还能查到，说明有 bug
        except Exception:
            pass




