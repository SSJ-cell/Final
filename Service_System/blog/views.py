from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json

from .models import Post
from .forms import PostForm
from rest_framework import viewsets
from .serializers import PostSerializer

# 세션별 사용자가 직접 입력한 '실제 만진 횟수(actual_count)' 임시 저장소
USER_ACTUAL_COUNTS = {"default": 5}


def _compute_stats(actual_count=None, today_only=False):
    qs = Post.objects.all().order_by('-published_date')
    if today_only:
        today = timezone.localdate()
        qs = qs.filter(published_date__date=today)

    total_recorded = qs.count()
    false_alarm_cnt = sum(1 for p in qs if "[오탐]" in (p.text or "") or "[오탐]" in (p.title or ""))
    valid_cnt = max(0, total_recorded - false_alarm_cnt)

    if actual_count is None:
        actual_count = USER_ACTUAL_COUNTS.get("default", valid_cnt)
    else:
        USER_ACTUAL_COUNTS["default"] = actual_count

    error_cnt = abs(valid_cnt - actual_count)
    if actual_count > 0:
        accuracy_pct = max(0.0, round((1.0 - (error_cnt / float(actual_count))) * 100.0, 1))
    else:
        accuracy_pct = 100.0 if valid_cnt == 0 else 0.0

    return {
        "total_recorded": total_recorded,
        "false_alarm_count": false_alarm_cnt,
        "valid_touch_count": valid_cnt,
        "actual_user_count": actual_count,
        "error_count": error_cnt,
        "accuracy_pct": accuracy_pct,
    }


def post_list(request):
    posts = Post.objects.filter(
        published_date__lte=timezone.now()
    ).order_by('-published_date')
    actual_param = request.GET.get("actual")
    actual_val = int(actual_param) if (actual_param and actual_param.isdigit()) else None
    stats = _compute_stats(actual_count=actual_val, today_only=False)
    return render(request, 'blog/post_list.html', {'posts': posts, 'stats': stats})


def post_detail(request, pk):
    post = get_object_or_404(Post, pk=pk)
    return render(request, 'blog/post_detail.html', {'post': post})


def post_new(request):
    if request.method == "POST":
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.published_date = timezone.now()
            post.save()
            return redirect('post_detail', pk=post.pk)
    else:
        form = PostForm()
    return render(request, 'blog/post_edit.html', {'form': form})


def post_edit(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if request.method == "POST":
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.published_date = timezone.now()
            post.save()
            return redirect('post_detail', pk=post.pk)
    else:
        form = PostForm(instance=post)
    return render(request, 'blog/post_edit.html', {'form': form})


def js_test(request):
    return render(request, 'blog/js_test.html', {})


@csrf_exempt
def study_stats(request):
    """
    [교수님 피드백 반영 신규 REST API: /api_root/stats/]
    - GET: 서버에 기록된 스마트폰 만짐 횟수 vs 사용자가 직접 센 실제 만진 횟수 비교 통계 반환
    - POST:
      1) actual_count 전달 시: 사용자가 직접 센 실제 만진 횟수 갱신 및 비교 결과 반환
      2) post_id + memo / is_false_alarm 전달 시: 특정 감지 기록에 한 줄 반성 메모 또는 [오탐] 태그 저장
    - 예외 처리: 잘못된 JSON, 음수 actual_count, 존재하지 않는 post_id에 대해 400/404 JSON 반환
    """
    if request.method == "POST":
        if request.body:
            try:
                body = json.loads(request.body.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return JsonResponse({"error": "잘못된 JSON 형식입니다."}, status=400)
        else:
            body = request.POST

        actual_in = body.get("actual_count")
        if actual_in is not None:
            try:
                parsed_actual = int(actual_in)
                if parsed_actual < 0:
                    return JsonResponse({"error": "actual_count는 0 이상의 정수여야 합니다."}, status=400)
                USER_ACTUAL_COUNTS["default"] = parsed_actual
            except (ValueError, TypeError):
                return JsonResponse({"error": "actual_count는 숫자여야 합니다."}, status=400)

        post_id = body.get("post_id")
        if post_id is not None:
            try:
                post = Post.objects.get(pk=int(post_id))
            except (ValueError, TypeError, Post.DoesNotExist):
                return JsonResponse({"error": f"존재하지 않는 게시물(post_id={post_id})입니다."}, status=404)

            memo = str(body.get("memo", "")).strip()
            is_false = body.get("is_false_alarm")
            base_text = post.text or ""
            if is_false is True or str(is_false).lower() == "true":
                if "[오탐]" not in base_text:
                    base_text = "[오탐] " + base_text
            elif is_false is False or str(is_false).lower() == "false":
                base_text = base_text.replace("[오탐] ", "").replace("[오탐]", "")

            if memo:
                base_text = f"{base_text} | 메모: {memo}"
            post.text = base_text
            post.save()

    actual_q = request.GET.get("actual_count")
    actual_val = None
    if actual_q is not None and actual_q != "":
        try:
            actual_val = int(actual_q)
            if actual_val < 0:
                return JsonResponse({"error": "actual_count는 0 이상이어야 합니다."}, status=400)
        except ValueError:
            return JsonResponse({"error": "actual_count는 숫자여야 합니다."}, status=400)

    today_only = request.GET.get("today_only") == "1"
    stats = _compute_stats(actual_count=actual_val, today_only=today_only)
    return JsonResponse(stats)


class blogImage(viewsets.ModelViewSet):
    queryset = Post.objects.all().order_by('-published_date')
    serializer_class = PostSerializer


IntruderImage = blogImage
