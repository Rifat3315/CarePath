from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from core.i18n import is_bn

from .assistant import answer

HISTORY_KEY = "assistant_history"
# example questions, shown in the site's language (Bangla mode also shows Banglish)
SUGGESTIONS = {
    "en": ["Which foods are good for diabetes?", "Which doctor should I see for knee pain?",
           "Where is a cancer hospital near Uttara?", "What should I eat with dengue?"],
    "bn": ["জ্বর হলে কোন ডাক্তার দেখাবো?", "ডায়াবেটিসে কী খাবেন?", "Dengue hole ki khabo?", "Uttara te cancer hospital kothay?"],
}


def chat(request):
    history = request.session.get(HISTORY_KEY, [])
    return render(request, "chatbot/chat.html", {"history": history, "suggestions": SUGGESTIONS["bn" if is_bn() else "en"]})


@require_POST
def send(request):
    message = request.POST.get("message", "").strip()
    history = request.session.get(HISTORY_KEY, [])
    reply = answer(message, history=[{"role": m["role"], "content": m["content"]} for m in history], user=request.user)
    if message:
        history += [
            {"role": "user", "content": message[:1000]},
            {"role": "assistant", "content": reply.text, "kind": reply.kind, "sources": reply.sources, "lang": reply.lang},
        ]
        request.session[HISTORY_KEY] = history[-20:]
    if request.headers.get("HX-Request"):
        return render(request, "chatbot/_exchange.html", {"message": message, "reply": reply})
    return redirect("chatbot:chat")


@require_POST
def clear(request):
    request.session.pop(HISTORY_KEY, None)
    return redirect("chatbot:chat")
