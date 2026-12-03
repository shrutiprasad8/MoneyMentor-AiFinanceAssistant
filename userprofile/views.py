from django.shortcuts import render, redirect, HttpResponseRedirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from userincome.models import Source
from .forms import User_Profile


@login_required(login_url='/authentication/login')
def userprofile(request):
    sources = Source.objects.filter(owner=request.user)
    if request.method == "POST":
        form = User_Profile(data=request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile Updated Successfully!')
    else:
        form = User_Profile(instance=request.user)
    return render(request, 'userprofile/profile.html', {'form': form, 'sources': sources})


@login_required(login_url='/authentication/login')
def addSource(request):
    if request.method == "POST":
        newSource = request.POST.get('Source', '').strip()
        if not newSource:
            return HttpResponseRedirect('/account/')
        if Source.objects.filter(name__iexact=newSource, owner=request.user).exists():
            messages.warning(request, "Income source already exists")
            return HttpResponseRedirect('/account/')
        Source.objects.create(name=newSource, owner=request.user)
        messages.success(request, 'Source added successfully')
    return HttpResponseRedirect('/account/')


@login_required(login_url='/authentication/login')
def deleteSource(request, id):
    obj = get_object_or_404(Source, pk=id, owner=request.user)
    obj.delete()
    messages.success(request, "Source deleted successfully")
    return HttpResponseRedirect('/account/')
