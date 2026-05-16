from http.client import responses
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

from app.db.repositories.comments import CommentsRepository

pytestmark = pytest.mark.asyncio
from fastapi import FastAPI
from httpx import AsyncClient
from httpx import ASGITransport
from app.db.repositories.users import UsersRepository
from app.models.domain.articles import Article
from app.models.domain.users import UserInDB, User
from app.services import jwt
from app.db.repositories.articles import ArticlesRepository


async def test_profile(
        app: FastAPI,
        client: AsyncClient,
        test_user: UserInDB,
) -> None:
    response = await client.get(
        app.url_path_for("profiles:get-profile", username="username"),
    )
    assert response.status_code == HTTP_200_OK

    data = response.json()
    assert data["profile"]["username"] == "username"


@pytest.mark.parametrize(
    "api_method, route_name",
    (
            ("GET", "profiles:get-profile"),
            ("POST", "profiles:follow-user"),
            ("DELETE", "profiles:unsubscribe-from-user"),
    )
)
async def test_user_can_not_retrieve_not_existing_profile(
        app: FastAPI,
        authorized_client: AsyncClient,
        api_method: str,
        route_name: str,
)->None:
    response = await authorized_client.request(api_method,app.url_path_for(route_name, username="not_existing_user"))
    assert response.status_code == HTTP_404_NOT_FOUND

async  def  test_user_can_add_comment_for_article(
        app: FastAPI,
        authorized_client: AsyncClient,
        test_article: Article,
)->None:
    created_comment_response = await authorized_client.post(
        app.url_path_for("comments:create-comment-for-article", slug=test_article.slug),
        json={"comment": {"body": "comment"}},
    )
    assert created_comment_response.status_code == HTTP_201_CREATED

    comments_for_article_response = await authorized_client.get(app.url_path_for("comments:get-comments-for-article",slug=test_article.slug))
    assert comments_for_article_response.status_code == HTTP_200_OK
    data = comments_for_article_response.json()
    assert len(data["comments"]) == 1
    assert data["comments"][0]["body"] == "comment"

async def test_user_can_delete_own_comment(
        app: FastAPI,
        authorized_client: AsyncClient,
        test_article: Article,
)->None:
    created_comment_response = await authorized_client.post(app.url_path_for("comments:create-comment-for-article", slug=test_article.slug),json={"comment": {"body": "comment"}})
    assert created_comment_response.status_code == HTTP_201_CREATED
    comment_id = created_comment_response.json()["comment"]["id"]
    delete_comment_response = await authorized_client.delete(app.url_path_for("comments:delete-comment-from-article", slug=test_article.slug,comment_id=comment_id))
    assert delete_comment_response.status_code == HTTP_204_NO_CONTENT
    comments_response = await authorized_client.get(
        app.url_path_for("comments:get-comments-for-article", slug=test_article.slug)
    )
    assert comments_response.status_code == HTTP_200_OK
    data = comments_response.json()
    assert len(data["comments"]) == 0

async def test_user_can_not_delete_not_authored_comment(
        app: FastAPI,
        authorized_client: AsyncClient,
        test_article: Article,
        pool:Pool,
)->None:
    async with pool.acquire() as conn:
        user_repo = UsersRepository(conn)
        oter_uesr = await user_repo.create_user(
            username="other_user",
            email="other@email.com",
            password="password",
        )
        comment_repo = CommentsRepository(conn)
        comment = await comment_repo.create_comment_for_article(
            body="other comment",article=test_article,user=oter_uesr
        )
    # 3. 当前用户尝试删除这个评论
    response = await authorized_client.delete(
        app.url_path_for(
            "comments:delete-comment-from-article",
            slug=test_article.slug,
            comment_id=str(comment.id_),
        )
    )
    # 4. 应该返回 403 Forbidden
    assert response.status_code == HTTP_403_FORBIDDEN

async def test_user_will_receive_error_for_not_existing_comment(
        app: FastAPI,
        authorized_client: AsyncClient,
        test_article: Article,
)->None:
    response = await authorized_client.delete(app.url_path_for("comments:delete-comment-from-article", slug=test_article.slug,comment_id="99999"))
    assert response.status_code == HTTP_404_NOT_FOUND

@pytest.mark.parametrize("api_method,route_name,following",(
        ("POST","profiles:follow-user",True),
        ("DELETE","profiles:unsubscribe-from-user",False),
        ),
                         )
async def test_user_can_change_following_for_another_user(
        app: FastAPI,
        authorized_client: AsyncClient,
        test_user: UserInDB,
        api_method: str,
        route_name: str,
        pool: Pool,
        following: bool,
) -> None:
    async with pool.acquire() as conn:
        user_repo = UsersRepository(conn)
        other_user = await user_repo.create_user(
            username="user_to_follow", password="password", email="follow@email.com"
        )

    # 如果是取消关注，需要先关注
    if api_method == "DELETE":
        await authorized_client.post(
            app.url_path_for("profiles:follow-user", username=other_user.username)
        )

    response = await authorized_client.request(
        api_method, app.url_path_for(route_name, username=other_user.username)
    )
    assert response.status_code == HTTP_200_OK
    resp = await authorized_client.get(
        app.url_path_for("profiles:get-profile", username=other_user.username)
    )
    assert resp.status_code == HTTP_200_OK
    data = resp.json()
    assert data["profile"]["following"] == following


