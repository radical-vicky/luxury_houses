# models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django_countries.fields import CountryField
import uuid

class UserProfile(models.Model):
    """Extended user profile for allauth users"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    date_of_birth = models.DateField(blank=True, null=True)
    profile_picture = models.ImageField(upload_to='profile_pics/', blank=True, null=True)
    id_number = models.CharField(max_length=20, blank=True, null=True)
    is_agent = models.BooleanField(default=False)
    is_property_owner = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} Profile"

class PropertyCategory(models.Model):
    """Categories for properties (Villas, Apartments, etc.)"""
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    icon_class = models.CharField(max_length=50, blank=True)  # For frontend icons
    
    class Meta:
        verbose_name_plural = "Property Categories"
    
    def __str__(self):
        return self.name

class Amenity(models.Model):
    """Property amenities"""
    name = models.CharField(max_length=100)
    icon_class = models.CharField(max_length=50, blank=True)
    
    class Meta:
        verbose_name_plural = "Amenities"
    
    def __str__(self):
        return self.name

class Property(models.Model):
    """Villa/Property model"""
    PROPERTY_STATUS = [
        ('available', 'Available'),
        ('rented', 'Rented'),
        ('maintenance', 'Under Maintenance'),
        ('sold', 'Sold'),
    ]
    
    PROPERTY_TYPE = [
        ('villa', 'Villa'),
        ('apartment', 'Apartment'),
        ('house', 'House'),
        ('condo', 'Condominium'),
        ('commercial', 'Commercial'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    description = models.TextField()
    property_type = models.CharField(max_length=20, choices=PROPERTY_TYPE, default='villa')
    category = models.ForeignKey(PropertyCategory, on_delete=models.SET_NULL, null=True, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    price_period = models.CharField(max_length=20, choices=[
        ('month', 'Per Month'),
        ('week', 'Per Week'),
        ('day', 'Per Day'),
        ('year', 'Per Year'),
    ], default='month')
    
    # Location details
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100, blank=True)
    country = CountryField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    
    # Property details
    bedrooms = models.PositiveIntegerField(default=1)
    bathrooms = models.PositiveIntegerField(default=1)
    square_feet = models.PositiveIntegerField(null=True, blank=True)
    lot_size = models.PositiveIntegerField(null=True, blank=True)
    
    # Status and ownership
    status = models.CharField(max_length=20, choices=PROPERTY_STATUS, default='available')
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='properties')
    agent = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='managed_properties')
    
    # Amenities
    amenities = models.ManyToManyField(Amenity, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    featured = models.BooleanField(default=False)
    
    class Meta:
        verbose_name_plural = "Properties"
        ordering = ['-created_at']
    
    def __str__(self):
        return self.title
    
    def is_available(self):
        return self.status == 'available'
    
    def get_primary_image(self):
        """Get the primary image or first image if no primary is set"""
        primary = self.images.filter(is_primary=True).first()
        if primary:
            return primary.image
        first_image = self.images.first()
        if first_image:
            return first_image.image
        return None

class PropertyImage(models.Model):
    """Multiple images for a property"""
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='property_images/')
    caption = models.CharField(max_length=100, blank=True)
    is_primary = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    
    class Meta:
        ordering = ['order', '-is_primary']
    
    def __str__(self):
        return f"Image for {self.property.title}"
    
    def save(self, *args, **kwargs):
        # Ensure only one primary image per property
        if self.is_primary:
            PropertyImage.objects.filter(property=self.property, is_primary=True).update(is_primary=False)
        super().save(*args, **kwargs)

class Booking(models.Model):
    """Property booking/reservation model"""
    BOOKING_STATUS = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='bookings')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookings')
    start_date = models.DateField()
    end_date = models.DateField()
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=BOOKING_STATUS, default='pending')
    special_requests = models.TextField(blank=True)
    number_of_guests = models.PositiveIntegerField(default=1)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Booking {self.id} - {self.property.title}"
    
    def duration_days(self):
        """Calculate duration in days"""
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days
        return 0
    
    def calculate_total_amount(self):
        """Calculate total amount based on property price and duration"""
        if self.property and self.start_date and self.end_date:
            duration = self.duration_days()
            if self.property.price_period == 'day':
                return self.property.price * duration
            elif self.property.price_period == 'week':
                return self.property.price * (duration / 7)
            elif self.property.price_period == 'month':
                return self.property.price * (duration / 30)
            elif self.property.price_period == 'year':
                return self.property.price * (duration / 365)
        return 0
    
    def save(self, *args, **kwargs):
        """Auto-calculate total amount before saving"""
        if not self.total_amount:
            self.total_amount = self.calculate_total_amount()
        super().save(*args, **kwargs)

class MpesaTransaction(models.Model):
    """M-Pesa transaction records"""
    TRANSACTION_STATUS = [
        ('pending', 'Pending'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]
    
    TRANSACTION_TYPE = [
        ('booking', 'Booking Payment'),
        ('deposit', 'Security Deposit'),
        ('refund', 'Refund'),
    ]
    
    # M-Pesa response fields
    merchant_request_id = models.CharField(max_length=100, blank=True)
    checkout_request_id = models.CharField(max_length=100, blank=True)
    result_code = models.IntegerField(null=True, blank=True)
    result_desc = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    mpesa_receipt_number = models.CharField(max_length=50, blank=True)
    transaction_date = models.DateTimeField(null=True, blank=True)
    phone_number = models.CharField(max_length=15)
    
    # Application fields
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE, default='booking')
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, null=True, blank=True, related_name='mpesa_transactions')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mpesa_transactions')
    status = models.CharField(max_length=20, choices=TRANSACTION_STATUS, default='pending')
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        receipt = self.mpesa_receipt_number or "No Receipt"
        return f"MPesa {receipt} - KSh {self.amount}"
    
    def is_successful(self):
        return self.status == 'success' and self.result_code == 0

class Review(models.Model):
    """Property reviews and ratings"""
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveIntegerField(choices=[(i, i) for i in range(1, 6)])  # 1-5 stars
    comment = models.TextField()
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['property', 'user']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Review by {self.user.username} for {self.property.title} - {self.rating} stars"
    
    def can_user_review(self, user):
        """Check if user can review this property (must have completed booking)"""
        return self.property.bookings.filter(
            user=user, 
            status__in=['completed', 'active']
        ).exists()

class ContactMessage(models.Model):
    """Contact form messages"""
    MESSAGE_STATUS = [
        ('new', 'New'),
        ('read', 'Read'),
        ('replied', 'Replied'),
        ('closed', 'Closed'),
    ]
    
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=15, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    property = models.ForeignKey(Property, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=MESSAGE_STATUS, default='new')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = "Contact Messages"
    
    def __str__(self):
        return f"Message from {self.name} - {self.subject}"

class FavoriteProperty(models.Model):
    """User's favorite properties"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorites')
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='favorited_by')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'property']
        verbose_name_plural = "Favorite Properties"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} favorites {self.property.title}"

# Signal handlers to create UserProfile automatically
from django.db.models.signals import post_save
from django.dispatch import receiver

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Create UserProfile automatically when a User is created"""
    if created:
        UserProfile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """Save UserProfile when User is saved"""
    if hasattr(instance, 'profile'):
        instance.profile.save()