from django.urls import path

from . import baholash_views, fan_views, resurs_markaz_views, resurs_views, tarkib_views, talaba_views, views

app_name = 'panel'

urlpatterns = [
    path('', views.bosh, name='bosh'),
    path('dastur/', views.dastur, name='dastur'),
    path('topshiriq/<int:fan_pk>/mavzu/<str:kalit>/', baholash_views.topshiriq_mavzu, name='topshiriq_mavzu'),
    path('topshiriq/<int:fan_pk>/mavzu/<str:kalit>/ochirish/', baholash_views.mavzu_topshirigini_ochirish,
         name='mavzu_topshirigini_ochirish'),
    path('topshiriq/<int:fan_pk>/<int:pk>/ochirish/', baholash_views.topshiriq_ochirish, name='topshiriq_ochirish'),
    path('pasport/', views.pasport, name='pasport'),

    path('yonalish/', fan_views.yonalish_tanlash, name='yonalish'),
    path('fanlar/', fan_views.fanlar, name='fanlar'),
    path('fanlar/<int:pk>/tarkib/', tarkib_views.tarkib, name='tarkib'),
    path('fanlar/<int:pk>/tarkib/<slug:qism>/yangi/', tarkib_views.tarkib_forma, name='tarkib_yangi'),
    path('fanlar/<int:pk>/tarkib/<slug:qism>/<str:kalit>/', tarkib_views.tarkib_forma, name='tarkib_tahrir'),
    path('fanlar/<int:pk>/tarkib/<slug:qism>/<str:kalit>/ochirish/', tarkib_views.tarkib_ochirish, name='tarkib_ochirish'),
    path('fanlar/yangi/', fan_views.fan_forma, name='fan_yangi'),
    path('fanlar/<int:pk>/', fan_views.fan_forma, name='fan'),
    path('fanlar/<int:pk>/ochirish/', fan_views.fan_ochirish, name='fan_ochirish'),

    path('natija/yangi/', views.natija_forma, name='natija_yangi'),
    path('natija/<int:pk>/', views.natija_forma, name='natija'),
    path('natija/<int:pk>/ochirish/', views.natija_ochirish, name='natija_ochirish'),

    path('indikator/yangi/', views.indikator_forma, name='indikator_yangi'),
    path('indikator/<int:pk>/', views.indikator_forma, name='indikator'),
    path('indikator/<int:pk>/ochirish/', views.indikator_ochirish, name='indikator_ochirish'),

    path('mavzular/', views.mavzular, name='mavzular'),
    path('mavzu/yangi/', views.mavzu_forma, name='mavzu_yangi'),
    path('mavzu/<int:pk>/', views.mavzu_forma, name='mavzu'),
    path('mavzu/<int:pk>/ochirish/', views.mavzu_ochirish, name='mavzu_ochirish'),
    path('mavzu/<int:pk>/holat/', views.mavzu_holat, name='mavzu_holat'),
    path('mavzu/<int:mavzu_pk>/material/', views.material_qoshish, name='material_qoshish'),
    path('material/<int:pk>/ochirish/', views.material_ochirish, name='material_ochirish'),
    path('mavzu/<int:mavzu_pk>/atama/', views.atama_qoshish, name='atama_qoshish'),
    path('atama/<int:pk>/ochirish/', views.atama_ochirish, name='atama_ochirish'),

    path('baholash/', baholash_views.baholash, name='baholash'),
    path('baholash/<int:fan_pk>/', baholash_views.baholash_fan, name='baholash_fan'),
    path('baholash/<int:fan_pk>/<str:kalit>/', baholash_views.baholash_indikator, name='baholash_indikator'),

    path('resurslar/', resurs_markaz_views.yonalishlar_sahifasi, name='resurslar'),
    path('resurslar/jadval/', resurs_views.resurslar, name='resurs_jadval'),
    path('resurslar/yonalish/<int:pk>/', resurs_markaz_views.yonalish, name='resurs_yonalish'),
    path('resurslar/fan/<int:pk>/', resurs_markaz_views.fan, name='resurs_fan'),
    path('resurslar/fan/<int:pk>/natija/<int:raqam>/', resurs_markaz_views.natija, name='resurs_natija'),
    path('resurslar/fan/<int:pk>/indikator/<str:kalit>/', resurs_markaz_views.indikator, name='resurs_indikator'),
    path('resurslar/<int:pk>/<slug:bolim>/', resurs_views.resurs_bolim, name='resurs_bolim'),

    path('javoblar/', talaba_views.javoblar, name='javoblar'),
    path('javob/<int:pk>/', talaba_views.javob, name='javob'),
    path('talabalar/', talaba_views.talabalar, name='talabalar'),
    path('talaba/<int:pk>/', talaba_views.talaba, name='talaba'),

    path('royxat/<str:tur>/', views.royxat, name='royxat'),
    path('royxat/<str:tur>/<int:pk>/', views.royxat, name='royxat_tahrir'),

    path('import/', views.excel_import, name='import'),
    path('import/shablon/', views.shablon_yuklash, name='shablon'),
]
