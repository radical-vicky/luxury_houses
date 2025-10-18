# villa/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Q, Avg
from .models import Property, Booking, FavoriteProperty, Review, ContactMessage, MpesaTransaction
import json
from datetime import datetime

# Try to import MpesaGateway, but provide a fallback
try:
    from .mpesa.utils import MpesaGateway
    MPESA_AVAILABLE = True
except ImportError:
    MPESA_AVAILABLE = False
    print("M-Pesa module not available. Payment features will be disabled.")

def property_list(request):
    properties = Property.objects.filter(status='available')
    
    # Basic filtering
    property_type = request.GET.get('property_type')
    city = request.GET.get('city')
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    
    if property_type:
        properties = properties.filter(property_type=property_type)
    if city:
        properties = properties.filter(city__icontains=city)
    if min_price:
        properties = properties.filter(price__gte=min_price)
    if max_price:
        properties = properties.filter(price__lte=max_price)
    
    context = {
        'properties': properties,
        'cities': Property.objects.values_list('city', flat=True).distinct(),
    }
    return render(request, 'properties/property_list.html', context)

def property_detail(request, pk):
    property = get_object_or_404(Property, pk=pk)
    
    # Get related properties
    related_properties = Property.objects.filter(
        city=property.city,
        status='available'
    ).exclude(id=property.id)[:4]
    
    # Get approved reviews
    reviews = property.reviews.filter(is_approved=True)
    average_rating = reviews.aggregate(Avg('rating'))['rating__avg'] if reviews else None
    
    # Check if user has favorited this property
    is_favorited = False
    if request.user.is_authenticated:
        is_favorited = FavoriteProperty.objects.filter(
            user=request.user, property=property
        ).exists()
    
    context = {
        'property': property,
        'related_properties': related_properties,
        'reviews': reviews,
        'average_rating': average_rating,
        'is_favorited': is_favorited,
    }
    return render(request, 'properties/property_detail.html', context)

@login_required
def toggle_favorite(request, property_id):
    property = get_object_or_404(Property, id=property_id)
    
    if request.method == 'POST':
        favorite, created = FavoriteProperty.objects.get_or_create(
            user=request.user, property=property
        )
        
        if not created:
            favorite.delete()
            is_favorited = False
            messages.success(request, 'Removed from favorites')
        else:
            is_favorited = True
            messages.success(request, 'Added to favorites')
        
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'is_favorited': is_favorited})
    
    return redirect('property_detail', pk=property_id)

@login_required
def favorite_properties(request):
    favorites = FavoriteProperty.objects.filter(user=request.user)
    return render(request, 'favorite_properties.html', {'favorites': favorites})

@login_required
def create_booking(request, property_id):
    property = get_object_or_404(Property, id=property_id)
    
    if request.method == 'POST':
        try:
            start_date = request.POST.get('start_date')
            end_date = request.POST.get('end_date')
            number_of_guests = int(request.POST.get('number_of_guests', 1))
            special_requests = request.POST.get('special_requests', '')
            
            # Validate dates
            if not start_date or not end_date:
                messages.error(request, 'Please select both check-in and check-out dates.')
                return render(request, 'bookings/create_booking.html', {'property': property})
            
            start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_date_obj = datetime.strptime(end_date, '%Y-%m-%d').date()
            
            if start_date_obj >= end_date_obj:
                messages.error(request, 'Check-out date must be after check-in date.')
                return render(request, 'bookings/create_booking.html', {'property': property})
            
            if start_date_obj < datetime.now().date():
                messages.error(request, 'Check-in date cannot be in the past.')
                return render(request, 'bookings/create_booking.html', {'property': property})
            
            # Calculate duration and total amount
            duration_days = (end_date_obj - start_date_obj).days
            total_amount = property.price * duration_days
            
            # Create booking
            booking = Booking.objects.create(
                property=property,
                user=request.user,
                start_date=start_date,
                end_date=end_date,
                number_of_guests=number_of_guests,
                special_requests=special_requests,
                total_amount=total_amount,
                status='pending'
            )
            
            messages.success(request, 'Booking created successfully!')
            return redirect('booking_success', pk=booking.id)
            
        except ValueError as e:
            messages.error(request, 'Invalid date format. Please use the date picker.')
        except Exception as e:
            messages.error(request, f'Error creating booking: {str(e)}')
    
    return render(request, 'bookings/create_booking.html', {'property': property})

@login_required
def booking_success(request, pk):
    booking = get_object_or_404(Booking, id=pk, user=request.user)
    return render(request, 'bookings/booking_success.html', {'booking': booking})

@login_required
def booking_detail(request, pk):
    booking = get_object_or_404(Booking, id=pk, user=request.user)
    return render(request, 'bookings/booking_detail.html', {'booking': booking})

@login_required
def user_bookings(request):
    bookings = Booking.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'bookings/user_bookings.html', {'bookings': bookings})

@login_required
def test_mpesa(request):
    """Test M-Pesa integration"""
    if not MPESA_AVAILABLE:
        messages.error(request, 'M-Pesa module not available')
        return render(request, 'payments/test_mpesa.html')
    
    mpesa = MpesaGateway()
    
    # Test 1: Authentication
    auth_result = mpesa.test_authentication()
    
    # Test 2: STK Push with test number
    test_response = {}
    if auth_result:
        test_response = mpesa.stk_push(
            phone_number="254708374149",
            amount=1,
            account_reference="TEST123",
            transaction_desc="Test Payment"
        )
    
    context = {
        'auth_result': auth_result,
        'test_response': test_response,
        'mpesa_available': MPESA_AVAILABLE,
    }
    
    return render(request, 'payments/test_mpesa.html', context)

@login_required
def initiate_mpesa_payment(request, booking_id):
    if not MPESA_AVAILABLE:
        messages.error(request, 'M-Pesa payment is currently unavailable.')
        return redirect('booking_detail', pk=booking_id)
    
    booking = get_object_or_404(Booking, id=booking_id, user=request.user)
    
    if request.method == 'GET':
        # Just show the payment form for GET requests
        return render(request, 'payments/initiate_payment.html', {'booking': booking})
    
    # Handle POST request (form submission)
    if request.method == 'POST':
        phone_number = request.POST.get('phone_number')
        
        if not phone_number:
            messages.error(request, 'Please provide a phone number')
            return render(request, 'payments/initiate_payment.html', {'booking': booking})
        
        # Clean phone number
        phone_number = phone_number.strip().replace('+', '').replace(' ', '').replace('-', '')
        
        # Format validation
        if phone_number.startswith('0') and len(phone_number) == 10:
            phone_number = '254' + phone_number[1:]
        elif phone_number.startswith('7') and len(phone_number) == 9:
            phone_number = '254' + phone_number
        elif not (phone_number.startswith('254') and len(phone_number) == 12):
            messages.error(request, 'Invalid phone number format. Use: 0712345678')
            return render(request, 'payments/initiate_payment.html', {'booking': booking})
        
        # For sandbox, use test amount if actual amount is too high
        amount = int(booking.total_amount)
        if amount > 1000:  # If amount is too high for testing, use 1 KES
            amount = 1
            messages.info(request, 'Using test amount of 1 KES for sandbox environment')
        
        try:
            print(f"=== Initiating M-Pesa Payment ===")
            print(f"Booking ID: {booking.id}")
            print(f"Phone: {phone_number}")
            print(f"Amount: {amount}")
            print(f"Property: {booking.property.title}")
            
            mpesa = MpesaGateway()
            response = mpesa.stk_push(
                phone_number=phone_number,
                amount=amount,
                account_reference=str(booking.id),
                transaction_desc=f"Booking {booking.id}"
            )
            
            print(f"=== M-Pesa Final Response ===")
            print(json.dumps(response, indent=2))
            
            if response.get('ResponseCode') == '0':
                # Success
                MpesaTransaction.objects.create(
                    merchant_request_id=response.get('MerchantRequestID', ''),
                    checkout_request_id=response.get('CheckoutRequestID', ''),
                    amount=amount,
                    phone_number=phone_number,
                    transaction_type='booking',
                    booking=booking,
                    user=request.user,
                    status='pending'
                )
                
                messages.success(request, '✅ Payment request sent to your phone. Please check for M-Pesa prompt.')
                return redirect('booking_detail', pk=booking.id)
            else:
                error_msg = response.get('errorMessage') or response.get('ResponseDescription') or 'Unknown error'
                error_code = response.get('errorCode') or response.get('ResponseCode', 'No code')
                
                detailed_error = f'Failed: {error_msg} (Code: {error_code})'
                messages.error(request, detailed_error)
                
                # Log detailed error for debugging
                print(f"❌ M-Pesa Error: {detailed_error}")
                print(f"❌ Full Error Response: {response}")
                
        except Exception as e:
            error_msg = f'System error: {str(e)}'
            messages.error(request, error_msg)
            print(f"❌ Exception in M-Pesa payment: {str(e)}")
    
    return render(request, 'payments/initiate_payment.html', {'booking': booking})

def mpesa_callback(request):
    """Handle M-Pesa callback"""
    if not MPESA_AVAILABLE:
        return JsonResponse({'result': 'error', 'message': 'M-Pesa not available'}, status=400)
    
    if request.method == 'POST':
        try:
            print("=== M-Pesa Callback Received ===")
            print(f"Raw body: {request.body}")
            
            data = json.loads(request.body)
            print(f"Parsed data: {json.dumps(data, indent=2)}")
            
            callback_data = data.get('Body', {}).get('stkCallback', {})
            
            checkout_request_id = callback_data.get('CheckoutRequestID')
            result_code = callback_data.get('ResultCode')
            result_desc = callback_data.get('ResultDesc')
            
            print(f"CheckoutRequestID: {checkout_request_id}")
            print(f"ResultCode: {result_code}")
            print(f"ResultDesc: {result_desc}")
            
            if not checkout_request_id:
                print("❌ No CheckoutRequestID in callback")
                return JsonResponse({'result': 'error', 'message': 'No CheckoutRequestID'}, status=400)
            
            # Find the transaction
            try:
                transaction = MpesaTransaction.objects.get(
                    checkout_request_id=checkout_request_id
                )
                print(f"✅ Found transaction: {transaction.id}")
                
                if result_code == 0:
                    # Successful transaction
                    print("✅ Transaction successful")
                    callback_metadata = callback_data.get('CallbackMetadata', {}).get('Item', [])
                    
                    print(f"Callback metadata: {callback_metadata}")
                    
                    for item in callback_metadata:
                        if item.get('Name') == 'MpesaReceiptNumber':
                            transaction.mpesa_receipt_number = item.get('Value', '')
                            print(f"Receipt: {item.get('Value')}")
                        elif item.get('Name') == 'Amount':
                            transaction.amount = item.get('Value', 0)
                            print(f"Amount: {item.get('Value')}")
                        elif item.get('Name') == 'TransactionDate':
                            transaction.transaction_date = item.get('Value', '')
                            print(f"Date: {item.get('Value')}")
                        elif item.get('Name') == 'PhoneNumber':
                            transaction.phone_number = item.get('Value', '')
                            print(f"Phone: {item.get('Value')}")
                    
                    transaction.result_code = result_code
                    transaction.result_desc = result_desc
                    transaction.status = 'success'
                    transaction.save()
                    
                    # Update booking status
                    if transaction.booking:
                        transaction.booking.status = 'confirmed'
                        transaction.booking.save()
                        print(f"✅ Booking {transaction.booking.id} confirmed")
                        
                else:
                    # Failed transaction
                    print(f"❌ Transaction failed: {result_desc}")
                    transaction.result_code = result_code
                    transaction.result_desc = result_desc
                    transaction.status = 'failed'
                    transaction.save()
                    
                    if transaction.booking:
                        transaction.booking.status = 'cancelled'
                        transaction.booking.save()
                        print(f"❌ Booking {transaction.booking.id} cancelled")
                
                return JsonResponse({'result': 'success'})
                
            except MpesaTransaction.DoesNotExist:
                print(f"❌ Transaction not found for CheckoutRequestID: {checkout_request_id}")
                return JsonResponse({'result': 'error', 'message': 'Transaction not found'}, status=404)
            
        except json.JSONDecodeError as e:
            print(f"❌ JSON decode error: {e}")
            return JsonResponse({'result': 'error', 'message': 'Invalid JSON'}, status=400)
        except Exception as e:
            print(f"❌ Callback processing error: {str(e)}")
            return JsonResponse({'result': 'error', 'message': str(e)}, status=400)
    
    print("❌ Invalid method for callback")
    return JsonResponse({'result': 'invalid method'}, status=405)

@login_required
def create_review(request, property_id):
    property = get_object_or_404(Property, id=property_id)
    
    if request.method == 'POST':
        rating = request.POST.get('rating')
        comment = request.POST.get('comment', '')
        
        if not rating:
            messages.error(request, 'Please provide a rating.')
            return render(request, 'create_review.html', {'property': property})
        
        # Check if user has completed booking for this property
        has_booking = Booking.objects.filter(
            property=property, 
            user=request.user, 
            status__in=['completed', 'active', 'confirmed']
        ).exists()
        
        if not has_booking:
            messages.error(request, 'You can only review properties you have booked.')
            return redirect('property_detail', pk=property.id)
        
        # Check if user already reviewed this property
        existing_review = Review.objects.filter(property=property, user=request.user).first()
        if existing_review:
            messages.error(request, 'You have already reviewed this property.')
            return redirect('property_detail', pk=property.id)
        
        # Create review
        Review.objects.create(
            property=property,
            user=request.user,
            rating=int(rating),
            comment=comment,
            is_approved=False  # Require admin approval
        )
        
        messages.success(request, 'Review submitted successfully! It will be visible after approval.')
        return redirect('property_detail', pk=property.id)
    
    return render(request, 'create_review.html', {'property': property})

def contact_view(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        phone = request.POST.get('phone', '')
        subject = request.POST.get('subject')
        message = request.POST.get('message')
        property_id = request.POST.get('property')
        
        property_obj = None
        if property_id:
            try:
                property_obj = Property.objects.get(id=property_id)
            except Property.DoesNotExist:
                pass
        
        ContactMessage.objects.create(
            name=name,
            email=email,
            phone=phone,
            subject=subject,
            message=message,
            property=property_obj
        )
        
        messages.success(request, 'Your message has been sent successfully! We will get back to you soon.')
        return redirect('contact')
    
    property_id = request.GET.get('property')
    property_obj = None
    if property_id:
        try:
            property_obj = Property.objects.get(id=property_id)
        except Property.DoesNotExist:
            pass
    
    return render(request, 'contact.html', {'property': property_obj})

def search_properties(request):
    query = request.GET.get('q', '')
    properties = Property.objects.filter(status='available')
    
    if query:
        properties = properties.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(city__icontains=query) |
            Q(address__icontains=query)
        )
    
    context = {
        'properties': properties,
        'query': query,
        'results_count': properties.count()
    }
    return render(request, 'search_results.html', context)

def about_view(request):
    """About page view"""
    return render(request, 'about.html')

def terms_view(request):
    """Terms and conditions view"""
    return render(request, 'terms.html')

def privacy_view(request):
    """Privacy policy view"""
    return render(request, 'privacy.html')

@login_required
def dashboard(request):
    """User dashboard"""
    user_bookings_count = Booking.objects.filter(user=request.user).count()
    user_favorites_count = FavoriteProperty.objects.filter(user=request.user).count()
    user_reviews_count = Review.objects.filter(user=request.user).count()
    
    context = {
        'bookings_count': user_bookings_count,
        'favorites_count': user_favorites_count,
        'reviews_count': user_reviews_count,
    }
    return render(request, 'dashboard.html', context)