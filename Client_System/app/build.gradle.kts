plugins {
    alias(libs.plugins.android.application)
}

android {
    namespace = "com.example.imageviewdemo"
    compileSdk {
        version = release(37)
    }

    defaultConfig {
        applicationId = "com.example.imageviewdemo"
        minSdk = 24
        targetSdk = 37
        versionCode = 1
        versionName = "1.0"

        val apiToken = System.getenv("BLOG_TOKEN") ?: ""
        buildConfigField("String", "API_TOKEN", "\"$apiToken\"")
    }

    buildFeatures {
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
}

dependencies {
    implementation(libs.appcompat)
    implementation(libs.material)
    implementation(libs.recyclerview)
}
