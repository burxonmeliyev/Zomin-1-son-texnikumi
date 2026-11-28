from django.shortcuts import render

from courses.statistika import tayyorlik_hisoboti

# Resurs tarkibi (tanlov talabidagi 7 ta bo'lim).
# `url` hozircha '#' — keyingi bosqichlarda tegishli sahifalarga ulanadi.
RESURS_TARKIBI = [
    {
        'nomi': "Mavzular to'plami",
        'izoh': "Fan bo'yicha barcha mavzular tizimli tartibda.",
        'ikonka': 'bi-journal-bookmark-fill',
        'rang': '#1E5EFF',
        'url': '#',
    },
    {
        'nomi': "Taqdimot materiallari",
        'izoh': "Har bir mavzu uchun slayd-taqdimotlar.",
        'ikonka': 'bi-file-earmark-slides-fill',
        'rang': '#8B5CF6',
        'url': '#',
    },
    {
        'nomi': "Ta'lim texnologiyalari",
        'izoh': "Interfaol metodlar va pedagogik texnologiyalar.",
        'ikonka': 'bi-lightbulb-fill',
        'rang': '#F59E0B',
        'url': '#',
    },
    {
        'nomi': "Glossariy",
        'izoh': "Fan atamalari va ularning qisqa izohlari.",
        'ikonka': 'bi-book-half',
        'rang': '#10B981',
        'url': '#',
    },
    {
        'nomi': "Media materiallar",
        'izoh': "Video darslar, audio va animatsiyalar.",
        'ikonka': 'bi-play-btn-fill',
        'rang': '#EC4899',
        'url': '#',
    },
    {
        'nomi': "Baholash vositalari",
        'izoh': "Testlar, topshiriqlar va nazorat savollari.",
        'ikonka': 'bi-patch-check-fill',
        'rang': '#EF4444',
        'url': '#',
    },
    {
        'nomi': "Vizual-didaktik resurslar",
        'izoh': "Sxemalar, infografika va jadvallar.",
        'ikonka': 'bi-diagram-3-fill',
        'rang': '#06B6D4',
        'url': '#',
    },
]


def home(request):
    hisobot = tayyorlik_hisoboti()
    context = {
        # Statistika — bazadan (testlar va atamalar keyingi bosqichlarda)
        'mavzular_soni': hisobot['jami'],
        'video_soni': hisobot['videolar'],
        'test_soni': 0,
        'atama_soni': 0,
        'tayyorlik': hisobot,
        'tarkib': RESURS_TARKIBI,
    }
    return render(request, 'core/home.html', context)


def sahifa_topilmadi(request, exception=None):
    return render(request, '404.html', status=404)
