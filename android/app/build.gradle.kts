plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// Số phiên bản tăng theo lần build trên GitHub (để cài đè bản cũ được)
val buildNo = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()

android {
    namespace = "vn.apptuvi.phone"
    compileSdk = 35

    defaultConfig {
        applicationId = "vn.apptuvi.phone"
        minSdk = 29
        targetSdk = 35
        versionCode = buildNo
        versionName = "1.0.$buildNo"
    }

    signingConfigs {
        // Khóa ký cố định (giống khóa debug của Android) để bản mới cài đè được bản cũ, không mất cài đặt.
        create("fixed") {
            storeFile = file("../apptuvi.keystore")
            storePassword = "android"
            keyAlias = "apptuvi"
            keyPassword = "android"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("fixed")
        }
        debug {
            signingConfig = signingConfigs.getByName("fixed")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    lint {
        abortOnError = false
        checkReleaseBuilds = false
    }
}
