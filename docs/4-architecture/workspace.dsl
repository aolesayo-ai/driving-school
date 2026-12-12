workspace "DriveSlot" "Practical driving lessons of a small driving school: publish slots, book, confirm, record." {

    model {
        learner = person "Learner" "Finds a free slot and books driving lessons"
        instructor = person "Instructor" "Publishes free slots, confirms lessons and records their result"

        driveSlot = softwareSystem "DriveSlot" "The schedule and the lessons of one driving school" {
            webApp = container "Web App" "Pages for learners and instructors; no business rules" "HTML, JavaScript" "Browser"
            api = container "API" "Business rules, the life cycle of a lesson and the REST API" "Python"
            database = container "Database" "Learners, instructors, cars, slots, lessons and the SMS to send" "SQLite" "Database"
        }

        smsService = softwareSystem "SMS Service" "Delivers SMS to the phones of learners and instructors" "External"

        learner -> webApp "Finds slots and books lessons with"
        instructor -> webApp "Publishes slots, confirms and records lessons with"
        webApp -> api "Calls" "JSON/HTTP"
        api -> database "Reads and writes slots and lessons in" "SQL"
        api -> smsService "Sends notifications through" "HTTPS"
    }

    views {
        systemContext driveSlot "context" {
            include *
            autolayout tb
        }
        container driveSlot "containers" {
            include *
            autolayout tb
        }
        styles {
            element "Person" {
                shape Person
                background #08427b
                color #ffffff
            }
            element "Software System" {
                background #1168bd
                color #ffffff
            }
            element "External" {
                background #8a8a8a
                color #ffffff
            }
            element "Container" {
                background #438dd5
                color #ffffff
            }
            element "Database" {
                shape Cylinder
            }
            element "Browser" {
                shape WebBrowser
            }
        }
    }
}
