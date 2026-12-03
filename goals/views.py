from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from .models import Goal
from .forms import GoalForm, AddAmountForm


@login_required(login_url='/authentication/login')
def add_goal(request):
    if request.method == 'POST':
        form = GoalForm(request.POST)
        if form.is_valid():
            goal = form.save(commit=False)
            goal.owner = request.user
            goal.save()
            messages.success(request, f'Goal "{goal.name}" created successfully!')
            return redirect('list_goals')
        else:
            messages.error(request, 'Please check the goal details and dates.')
    else:
        form = GoalForm()
    return render(request, 'goals/add_goals.html', {'form': form})


@login_required(login_url='/authentication/login')
def list_goals(request):
    goals = Goal.objects.filter(owner=request.user).order_by('end_date')
    add_amount_form = AddAmountForm()
    return render(request, 'goals/list_goals.html', {'goals': goals, 'add_amount_form': add_amount_form})


@login_required(login_url='/authentication/login')
def add_amount(request, goal_id):
    goal = get_object_or_404(Goal, pk=goal_id, owner=request.user)

    if request.method == 'POST':
        form = AddAmountForm(request.POST)
        if form.is_valid():
            additional_amount = form.cleaned_data['additional_amount']
            amount_required = goal.amount_to_save - goal.current_saved_amount

            if additional_amount > amount_required:
                messages.error(request, f'The maximum amount needed to achieve goal is : {amount_required}.')
            else:
                goal.current_saved_amount += additional_amount
                goal.save()

                if goal.current_saved_amount >= goal.amount_to_save:
                    send_congratulatory_email(request.user.email, goal)
                    messages.success(request, f'Congratulations! You achieved your goal "{goal.name}".')
                    goal.delete()
                else:
                    remaining = goal.amount_to_save - goal.current_saved_amount
                    messages.success(request, f'Amount successfully added. Total saved: {goal.current_saved_amount}.')
                    messages.info(request, f'Remaining to reach goal: {remaining}.')

    return redirect('list_goals')


def send_congratulatory_email(email, goal):
    if not email:
        return
    try:
        subject = 'Congratulations on achieving your goal!'
        message = (
            f'Dear User,\n\nCongratulations on achieving your goal "{goal.name}". '
            f'You have successfully saved {goal.amount_to_save}.\n\nKeep up the good work!\n\n'
            f'Best regards,\nMoneyMentor Team'
        )
        send_mail(subject, message, settings.EMAIL_HOST_USER, [email], fail_silently=True)
    except Exception:
        pass


@login_required(login_url='/authentication/login')
def delete_goal(request, goal_id):
    goal = get_object_or_404(Goal, id=goal_id, owner=request.user)
    goal.delete()
    messages.success(request, 'Goal deleted successfully.')
    return redirect('list_goals')
