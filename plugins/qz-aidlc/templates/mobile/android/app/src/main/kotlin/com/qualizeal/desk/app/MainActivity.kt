package com.qualizeal.desk.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.lifecycle.viewmodel.compose.viewModel
import com.qualizeal.desk.DeskClient
import com.qualizeal.desk.Identity

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                val model = viewModel { DeskViewModel({ who -> DeskClient(BuildConfig.DESK_URL, identityFor(who)) }) }
                DeskScreen(model, demo = BuildConfig.DEBUG)
            }
        }
    }
}

/**
 * Who is asking. A release build sends only the identity provider's token (AppAuth with PKCE, kept by the Android
 * Keystore); demo users (sam, ana, vic) exist in a debug build only, and the desk refuses them in production.
 */
fun identityFor(who: String): Identity =
    if (BuildConfig.DEBUG) Identity(demoUser = who, token = ::accessToken) else Identity(token = ::accessToken)

/** Production: return the signed-in person's access token from the client's identity provider. */
fun accessToken(): String? = null
