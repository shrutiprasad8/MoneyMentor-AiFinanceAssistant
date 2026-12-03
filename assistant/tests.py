import json
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from expenses.models import Expense, ExpenseLimit
from goals.models import Goal
from userincome.models import UserIncome


class MoneyMentorIntegrationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='tester',
            email='tester@example.com',
            password='password123',
        )

    def test_unauthenticated_redirects(self):
        for url_name in ['dashboard', 'expenses', 'income', 'forecast', 'list_goals', 'preferences', 'account', 'ai_assistant']:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 302, f"{url_name} should redirect when logged out")

    def test_all_authenticated_pages_render_200(self):
        self.client.login(username='tester', password='password123')
        for url_name in [
            'dashboard', 'expenses', 'add-expenses', 'stats',
            'income', 'add-income', 'income-summary', 'report',
            'forecast', 'list_goals', 'add_goal', 'preferences',
            'account', 'ai_assistant', 'ai_assistant_insights',
        ]:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f"{url_name} failed with status {resp.status_code}")

    def test_ai_assistant_auto_logging_and_undo(self):
        self.client.login(username='tester', password='password123')

        # 1. Multi-expense voice/text command
        res = self.client.post(
            reverse('ai_assistant_chat'),
            data=json.dumps({'message': 'Spent 250 on lunch and 120 on uber today', 'mode': 'voice'}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 200)
        payload = res.json()
        self.assertEqual(len(payload['actions']), 2)
        self.assertEqual(Expense.objects.filter(owner=self.user).count(), 2)
        categories = set(Expense.objects.filter(owner=self.user).values_list('category', flat=True))
        self.assertIn('food', categories)
        self.assertIn('transportation', categories)

        # Undo first expense
        undo_res = self.client.post(
            reverse('ai_assistant_undo'),
            data=json.dumps({'message_id': payload['message_id'], 'action_index': 0}),
            content_type='application/json',
        )
        self.assertEqual(undo_res.status_code, 200)
        self.assertEqual(Expense.objects.filter(owner=self.user).count(), 1)

        # 2. Income command
        res_inc = self.client.post(
            reverse('ai_assistant_chat'),
            data=json.dumps({'message': 'Add 50000 salary income today', 'mode': 'text'}),
            content_type='application/json',
        )
        self.assertEqual(res_inc.status_code, 200)
        self.assertEqual(UserIncome.objects.filter(owner=self.user).count(), 1)
        self.assertEqual(UserIncome.objects.get(owner=self.user).amount, 50000.0)

        # 3. Goal command
        res_goal = self.client.post(
            reverse('ai_assistant_chat'),
            data=json.dumps({'message': 'Create a goal to save 20000 for laptop in 3 months', 'mode': 'voice'}),
            content_type='application/json',
        )
        self.assertEqual(res_goal.status_code, 200)
        self.assertEqual(Goal.objects.filter(owner=self.user).count(), 1)

        # 4. Daily limit command
        res_lim = self.client.post(
            reverse('ai_assistant_chat'),
            data=json.dumps({'message': 'Set daily expense limit to 3500', 'mode': 'text'}),
            content_type='application/json',
        )
        self.assertEqual(res_lim.status_code, 200)
        self.assertEqual(ExpenseLimit.objects.get(owner=self.user).daily_expense_limit, 3500)

        # 5. Suggestions Q&A
        res_sug = self.client.post(
            reverse('ai_assistant_chat'),
            data=json.dumps({'message': 'Give me suggestions to save more', 'mode': 'text'}),
            content_type='application/json',
        )
        self.assertEqual(res_sug.status_code, 200)
        self.assertTrue(len(res_sug.json()['reply']) > 10)

    def test_case_insensitive_and_email_login(self):
        res_upper = self.client.post(reverse('login'), {'username': 'TESTER', 'password': 'password123'})
        self.assertEqual(res_upper.status_code, 302)
        self.client.logout()

        res_email = self.client.post(reverse('login'), {'username': 'tester@example.com', 'password': 'password123'})
        self.assertEqual(res_email.status_code, 302)

    def test_registration_auto_login_and_username_chars(self):
        val_res = self.client.post(
            reverse('validate-username'),
            data=json.dumps({'username': 'shruti_8'}),
            content_type='application/json',
        )
        self.assertEqual(val_res.status_code, 200)

        reg_res = self.client.post(
            reverse('register'),
            {'username': 'shruti_8', 'email': 'shruti8@example.com', 'password': 'password123'},
        )
        self.assertRedirects(reg_res, reverse('dashboard'))
        dash_res = self.client.get(reverse('dashboard'))
        self.assertEqual(dash_res.status_code, 200)

    def test_vercel_ephemeral_snapshot_restore(self):
        import datetime
        from MoneyMentor.vercel_sync import _restore_user_data, _serialize_user_data

        Expense.objects.create(
            owner=self.user,
            amount=320.0,
            date=datetime.date.today(),
            category='food',
            description='Dinner sync test',
        )
        token = _serialize_user_data(self.user)
        Expense.objects.filter(owner=self.user).delete()
        self.assertEqual(Expense.objects.filter(owner=self.user).count(), 0)

        _restore_user_data(self.user, token)
        self.assertEqual(Expense.objects.filter(owner=self.user, description='Dinner sync test').count(), 1)

    def test_preferences_currency_post_and_missing_key(self):
        self.client.login(username='tester', password='password123')
        res1 = self.client.post(reverse('preferences'), {'currency': 'USD - United States Dollar'})
        self.assertRedirects(res1, reverse('preferences'))

        res2 = self.client.post(reverse('preferences'), {})
        self.assertRedirects(res2, reverse('preferences'))

        get_res = self.client.get(reverse('preferences'))
        self.assertEqual(get_res.status_code, 200)
        self.assertContains(get_res, 'USD - United States Dollar')
