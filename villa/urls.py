# villa/urls.py or your main urls.py
from django.urls import path
from villa.views import (
    property_list, property_detail, toggle_favorite, favorite_properties,
    create_booking, booking_success, booking_detail, user_bookings,
    initiate_mpesa_payment, mpesa_callback, create_review, contact_view,
    search_properties, about_view, terms_view, privacy_view, dashboard,
    test_mpesa
)

urlpatterns = [
    # Properties - Update to use UUID
    path('', property_list, name='property_list'),
    path('properties/<uuid:pk>/', property_detail, name='property_detail'),  # Change to uuid
    path('properties/<uuid:property_id>/favorite/', toggle_favorite, name='toggle_favorite'),  # Change to uuid
    
    # Favorites
    path('favorites/', favorite_properties, name='favorite_properties'),
    
    # Bookings - Update to use UUID
    path('properties/<uuid:property_id>/book/', create_booking, name='create_booking'),  # Change to uuid
    path('bookings/success/<uuid:pk>/', booking_success, name='booking_success'),
    path('bookings/<uuid:pk>/', booking_detail, name='booking_detail'),
    path('bookings/', user_bookings, name='user_bookings'),
    
    # M-Pesa Payments
    path('bookings/<uuid:booking_id>/pay/', initiate_mpesa_payment, name='initiate_mpesa_payment'),
    
    # Other URLs
    path('mpesa/callback/', mpesa_callback, name='mpesa_callback'),
    path('test-mpesa/', test_mpesa, name='test_mpesa'),
    path('properties/<uuid:property_id>/review/', create_review, name='create_review'),  # Change to uuid
    path('contact/', contact_view, name='contact'),
    path('search/', search_properties, name='search_properties'),
    path('about/', about_view, name='about'),
    path('terms/', terms_view, name='terms'),
    path('privacy/', privacy_view, name='privacy'),
    path('dashboard/', dashboard, name='dashboard'),
]