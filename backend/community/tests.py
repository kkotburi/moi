from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()


class PostTests(APITestCase):
    def setUp(self):
        self.author = User.objects.create_user('a', password='x', nickname='작성자')
        self.other = User.objects.create_user('b', password='x', nickname='다른사람')

    def test_crud_like_comment(self):
        self.client.force_authenticate(self.author)
        res = self.client.post('/api/v1/posts/', {'title': '제목', 'content': '내용'})
        self.assertEqual(res.status_code, 201)
        pid = res.data['id']

        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.patch(f'/api/v1/posts/{pid}/', {'title': 'x'}).status_code, 403)
        self.assertEqual(self.client.post(f'/api/v1/posts/{pid}/likes/').status_code, 201)
        self.assertEqual(self.client.post(f'/api/v1/posts/{pid}/likes/').status_code, 409)
        self.assertEqual(self.client.post(f'/api/v1/posts/{pid}/comments/', {'content': '댓글'}).status_code, 201)

        self.client.force_authenticate(None)
        res = self.client.get(f'/api/v1/posts/{pid}/')
        self.assertEqual(res.data['like_count'], 1)
        self.assertEqual(len(res.data['comments']), 1)

        self.client.force_authenticate(self.author)
        self.assertEqual(self.client.delete(f'/api/v1/posts/{pid}/').status_code, 204)

    def test_following_feed(self):
        self.client.force_authenticate(self.author)
        self.client.post('/api/v1/posts/', {'title': '글', 'content': '내용'})
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/api/v1/posts/?following=true').data['count'], 0)
        self.other.followings.add(self.author)
        self.assertEqual(self.client.get('/api/v1/posts/?following=true').data['count'], 1)
