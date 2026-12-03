import json
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET, require_POST

from expenses.models import Expense
from goals.models import Goal
from userincome.models import UserIncome

from .ai_engine import generate_suggestions, process_user_message
from .models import AssistantMessage


@login_required(login_url='/authentication/login')
def assistant_page(request):
    history_qs = AssistantMessage.objects.filter(user=request.user).order_by('created_at', 'id')
    messages_list = []
    for m in history_qs:
        try:
            actions = json.loads(m.actions_json or '[]')
        except Exception:
            actions = []
        messages_list.append({
            'id': m.id,
            'role': m.role,
            'content': m.content,
            'input_mode': m.input_mode,
            'actions': actions,
            'created_at': m.created_at,
        })

    insights = generate_suggestions(request.user)
    return render(request, 'assistant/index.html', {
        'chat_messages': messages_list,
        'insights': insights,
    })


@login_required(login_url='/authentication/login')
@require_POST
def assistant_chat_api(request):
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except Exception:
        return JsonResponse({'error': 'Invalid JSON payload'}, status=400)

    message_text = (payload.get('message') or '').strip()
    mode = payload.get('mode', 'text')
    if mode not in ('text', 'voice'):
        mode = 'text'

    if not message_text:
        return JsonResponse({'error': 'Message cannot be empty'}, status=400)

    AssistantMessage.objects.create(
        user=request.user,
        role='user',
        content=message_text,
        input_mode=mode,
    )

    result = process_user_message(request.user, message_text, source_mode=mode)
    actions = result.get('actions', [])

    assistant_msg = AssistantMessage.objects.create(
        user=request.user,
        role='assistant',
        content=result['reply'],
        input_mode=mode,
        actions_json=json.dumps(actions),
    )

    insights = generate_suggestions(request.user)
    return JsonResponse({
        'message_id': assistant_msg.id,
        'reply': result['reply'],
        'actions': actions,
        'insights': insights,
    })


@login_required(login_url='/authentication/login')
@require_POST
def assistant_undo_api(request):
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except Exception:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    msg_id = payload.get('message_id')
    action_idx = int(payload.get('action_index', 0))
    msg = get_object_or_404(AssistantMessage, pk=msg_id, user=request.user, role='assistant')

    try:
        actions = json.loads(msg.actions_json or '[]')
    except Exception:
        actions = []

    if action_idx < 0 or action_idx >= len(actions):
        return JsonResponse({'error': 'Action not found'}, status=404)

    act = actions[action_idx]
    if act.get('status') == 'undone':
        return JsonResponse({'status': 'already_undone'})

    act_type = act.get('type')
    obj_id = act.get('id')
    if act_type == 'expense' and obj_id:
        Expense.objects.filter(pk=obj_id, owner=request.user).delete()
    elif act_type == 'income' and obj_id:
        UserIncome.objects.filter(pk=obj_id, owner=request.user).delete()
    elif act_type == 'goal' and obj_id:
        Goal.objects.filter(pk=obj_id, owner=request.user).delete()
    elif act_type == 'goal_contribution' and obj_id:
        goal = Goal.objects.filter(pk=obj_id, owner=request.user).first()
        if goal:
            dec = Decimal(str(act.get('added_amount', 0)))
            goal.current_saved_amount = max(Decimal('0.00'), goal.current_saved_amount - dec)
            goal.save()

    act['status'] = 'undone'
    actions[action_idx] = act
    msg.actions_json = json.dumps(actions)
    msg.save()

    return JsonResponse({
        'status': 'undone',
        'insights': generate_suggestions(request.user),
    })


@login_required(login_url='/authentication/login')
@require_POST
def assistant_clear_api(request):
    AssistantMessage.objects.filter(user=request.user).delete()
    return JsonResponse({'status': 'cleared'})


@login_required(login_url='/authentication/login')
@require_GET
def assistant_insights_api(request):
    return JsonResponse(generate_suggestions(request.user))
