plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "kr.talkaboutme.ontongscan"
    compileSdk = 35

    defaultConfig {
        applicationId = "kr.talkaboutme.ontongscan"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }

    // 개인용 앱: 업데이트 설치가 되도록 고정 서명 키를 저장소에 둔다 (설계 5.2).
    signingConfigs {
        create("release") {
            storeFile = file("keystore/release.jks")
            storePassword = "ontong-scan"
            keyAlias = "ontong"
            keyPassword = "ontong-scan"
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("release")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        buildConfig = true
    }
}

dependencies {
    testImplementation("junit:junit:4.13.2")
}
