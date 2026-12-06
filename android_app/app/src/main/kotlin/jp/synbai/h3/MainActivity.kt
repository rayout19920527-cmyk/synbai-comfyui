package jp.synbai.h3

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import jp.synbai.h3.ui.HomeScreen
import jp.synbai.h3.ui.ImageChatScreen
import jp.synbai.h3.ui.ImageReviewScreen
import jp.synbai.h3.ui.ImageSettingsScreen
import jp.synbai.h3.ui.ImageViewModel
import jp.synbai.h3.ui.JobsViewModel
import jp.synbai.h3.ui.NewJobScreen
import jp.synbai.h3.ui.ResultScreen
import jp.synbai.h3.ui.SettingsScreen
import jp.synbai.h3.ui.theme.DarkroomTheme
import jp.synbai.h3.ui.theme.Glyph
import jp.synbai.h3.ui.theme.Icon
import jp.synbai.h3.ui.theme.Ink
import jp.synbai.h3.ui.theme.Sfx

private data class NavTab(val route: String, val label: String, val glyph: Glyph)

private val TABS = listOf(
    NavTab("image", "画像", Glyph.IMAGE),
    NavTab("video", "動画", Glyph.FILM),
    NavTab("home", "履歴", Glyph.LOG),
    NavTab("settings", "設定", Glyph.SLIDERS),
)

/**
 * SYNBAI H3 Colab メイン画面。
 * 画像（H3-Image / Krea2）・動画（H3）・履歴・設定の 4 タブ構成。
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.parseColor("#0B0B0E")),
            navigationBarStyle = SystemBarStyle.dark(Color.parseColor("#141419")),
        )
        setContent {
            DarkroomTheme {
                SynbaiH3Root()
            }
        }
    }
}

@Composable
private fun SynbaiH3Root() {
    val nav = rememberNavController()
    val jobsVm: JobsViewModel = viewModel()
    val imageVm: ImageViewModel = viewModel()
    val backEntry by nav.currentBackStackEntryAsState()
    val currentRoute = backEntry?.destination?.route ?: "image"

    val review by imageVm.review.collectAsState()
    val jobs by jobsVm.jobs.collectAsState()
    val pendingReviewCount = review?.items?.size ?: 0
    val activeJobCount = jobs.count { it.isActive }

    val showBottomBar = currentRoute in TABS.map { it.route }

    Scaffold(
        modifier = Modifier
            .fillMaxSize()
            .background(Ink.Bg)
            .statusBarsPadding(),
        containerColor = Ink.Bg,
        bottomBar = {
            if (showBottomBar) {
                Column(
                    Modifier
                        .fillMaxWidth()
                        .background(Ink.Surface)
                        .navigationBarsPadding(),
                ) {
                    Box(Modifier.fillMaxWidth().height(1.dp).background(Ink.Line))
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 8.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.SpaceEvenly,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        TABS.forEach { tab ->
                            val sel = currentRoute == tab.route
                            val fg by animateColorAsState(
                                if (sel) Ink.Accent else Ink.TextMute,
                                tween(180),
                                label = "navFg",
                            )
                            val pillBg by animateColorAsState(
                                if (sel) Ink.AccentSoft else androidx.compose.ui.graphics.Color.Transparent,
                                tween(180),
                                label = "navPill",
                            )
                            val badgeCount = when (tab.route) {
                                "image" -> pendingReviewCount
                                "home" -> activeJobCount
                                else -> 0
                            }
                            Column(
                                horizontalAlignment = Alignment.CenterHorizontally,
                                modifier = Modifier
                                    .weight(1f)
                                    .clickable(
                                        interactionSource = remember { MutableInteractionSource() },
                                        indication = null,
                                    ) {
                                        if (!sel) {
                                            Sfx.tick()
                                            nav.navigate(tab.route) {
                                                popUpTo(nav.graph.findStartDestination().id) {
                                                    saveState = true
                                                }
                                                launchSingleTop = true
                                                restoreState = true
                                            }
                                        }
                                    },
                            ) {
                                Box(contentAlignment = Alignment.Center) {
                                    Box(
                                        Modifier
                                            .width(56.dp)
                                            .height(30.dp)
                                            .clip(CircleShape)
                                            .background(pillBg),
                                        contentAlignment = Alignment.Center,
                                    ) {
                                        Icon(tab.glyph, fg, 20.dp)
                                    }
                                    if (badgeCount > 0) {
                                        Box(
                                            Modifier
                                                .align(Alignment.TopEnd)
                                                .offset(x = (-4).dp, y = (-2).dp)
                                                .size(if (tab.route == "image") 18.dp else 9.dp)
                                                .clip(CircleShape)
                                                .background(Ink.Accent),
                                            contentAlignment = Alignment.Center,
                                        ) {
                                            if (tab.route == "image") {
                                                Text(
                                                    if (badgeCount > 9) "9+" else "$badgeCount",
                                                    color = Ink.OnAccent,
                                                    style = MaterialTheme.typography.labelSmall,
                                                )
                                            }
                                        }
                                    }
                                }
                                Spacer(Modifier.height(3.dp))
                                Text(tab.label, color = fg, style = MaterialTheme.typography.labelSmall)
                            }
                        }
                    }
                }
            }
        },
    ) { innerPadding ->
        Box(
            Modifier
                .fillMaxSize()
                .background(Ink.Bg)
                .padding(innerPadding)
                .imePadding(),
        ) {
            NavHost(navController = nav, startDestination = "image") {
                composable("image") {
                    ImageChatScreen(
                        vm = imageVm,
                        onReview = { nav.navigate("image_review") },
                        onSettings = { nav.navigate("image_settings") },
                    )
                }
                composable("image_review") {
                    ImageReviewScreen(
                        vm = imageVm,
                        onBack = { nav.popBackStack() },
                    )
                }
                composable("image_settings") {
                    ImageSettingsScreen(
                        vm = imageVm,
                        onBack = { nav.popBackStack() },
                    )
                }
                composable("video") {
                    NewJobScreen(
                        vm = jobsVm,
                        onSubmitted = {
                            nav.navigate("home") {
                                popUpTo(nav.graph.findStartDestination().id) { saveState = true }
                                launchSingleTop = true
                                restoreState = true
                            }
                        },
                    )
                }
                composable("home") {
                    HomeScreen(
                        vm = jobsVm,
                        onOpen = { id -> nav.navigate("result/$id") },
                    )
                }
                composable(
                    route = "result/{id}",
                    arguments = listOf(navArgument("id") { type = NavType.StringType }),
                ) { entry ->
                    val id = entry.arguments?.getString("id") ?: ""
                    ResultScreen(
                        vm = jobsVm,
                        id = id,
                        onBack = { nav.popBackStack() },
                    )
                }
                composable("settings") {
                    SettingsScreen(vm = jobsVm, onSaved = { imageVm.onProfileChanged() })
                }
            }
        }
    }
}
