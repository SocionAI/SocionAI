# Bookings, Staff Availability & Calendar Sync Guide

## Architecture
- **Staff Availability:** `staff_availability_rules` (`POST/GET /api/v1/engagement/availability`) in `partner-portal` and `PartnerMobileApp`.
- **Embeddable Booking Widgets:** `booking_widget_configs` (`POST/GET /api/v1/ecosystem/bookings/widgets`) with customizable slug and brand accent color (`#E32200`).
- **Calendar Sync:** `calendar_sync_configs` supports bidirectional sync configuration for `GOOGLE_CALENDAR` and external calendars.
