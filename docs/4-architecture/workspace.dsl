workspace "Clinic Appointment Booking" "C4 architecture of the clinic booking system." {
    !impliedRelationships false

    model {
        patient = person "Patient" "Chooses a doctor and books or cancels appointments."
        doctor = person "Doctor" "Manages appointment slots and records attendance outcomes."
        booking = softwareSystem "Clinic Appointment Booking" "Schedules clinic appointments and requests SMS confirmations." {
            web = container "Web App" "Displays available slots, bookings, and schedule forms in the browser." "HTML, CSS, JavaScript"
            api = container "Booking API" "Validates bookings, applies appointment rules, and submits or retries SMS requests." "Python, FastAPI"
            db = container "Database" "Stores appointment slots, bookings, and pending SMS confirmation requests." "SQLite" {
                tags "Database"
            }
        }
        sms = softwareSystem "SMS Service" "Accepts confirmation requests and sends SMS messages to patients." {
            tags "External System"
        }

        patient -> booking "Finds available times and manages appointments"
        doctor -> booking "Manages appointment slots and records outcomes"
        booking -> sms "Requests SMS confirmations"

        patient -> web "Searches for slots and manages bookings" "HTTPS"
        doctor -> web "Edits slots and records attendance outcomes" "HTTPS"
        web -> api "Requests slot availability and submits appointment actions" "HTTPS / JSON"
        api -> db "Reads availability and stores bookings and pending SMS requests" "SQL via Python sqlite3"
        api -> sms "Submits or retries confirmation requests with a stable ID" "HTTPS / JSON"
    }

    views {
        systemContext booking "context" {
            include *
            autoLayout tb
        }

        container booking "containers" {
            include *
            autoLayout tb
        }

        styles {
            element "Person" {
                background #164265
                color #ffffff
                shape Person
            }
            element "Software System" {
                background #165e88
                color #ffffff
            }
            element "Container" {
                background #17658d
                color #ffffff
            }
            element "External System" {
                background #475569
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
        }
    }
}
